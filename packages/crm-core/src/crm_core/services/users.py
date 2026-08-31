"""User/Client service."""

from typing import List, Dict, Any, Optional
from datetime import date
import re
from functools import wraps
from threading import RLock


_identity_write_lock = RLock()


def serialized_identity_write(method):
    """Keep email validation and its write together across API request threads."""
    @wraps(method)
    def wrapped(*args, **kwargs):
        with _identity_write_lock:
            return method(*args, **kwargs)
    return wrapped


class DuplicateEmailError(ValueError):
    """A nonempty email already belongs to another client."""


def normalize_email(email):
    if email is None or not email.strip():
        return None
    email = email.strip().lower()
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
        raise ValueError("Enter a valid email address")
    return email


def normalize_name(name):
    if not isinstance(name, str) or not name.strip():
        raise ValueError("Client name cannot be empty")
    return name.strip()

from crm_core.db import get_db
from crm_core.models import User


def get_or_create_user(name: str, city: str | None = None) -> User:
    """Look up a user by (name, city), or create one if none exists.

    The disambiguation contract:
    - ``city`` provided → exact (name, city) match. If found, reuse. If not, create.
    - ``city`` not provided → match on ``name`` alone. If exactly one exists,
      reuse it. If multiple exist, raises ``ValueError`` (ask the user for ``--city``).
      If zero exist, create one with ``city = NULL``.
    """
    name = normalize_name(name)
    conn = get_db()
    if city is not None:
        rows = conn.execute(
            "SELECT id, name, city, state, country, address, postal_code, "
            "email, phone, contact, created_at FROM users "
            "WHERE name = ? AND city = ?",
            [name, city],
        ).fetchall()
        if len(rows) > 1:
            raise ValueError(f"Multiple users named '{name}' in '{city}'. Select a client by ID.")
        if rows:
            return User(*rows[0])
    else:
        rows = conn.execute(
            "SELECT id, name, city, state, country, address, postal_code, "
            "email, phone, contact, created_at FROM users "
            "WHERE name = ?",
            [name],
        ).fetchall()
        if len(rows) == 1:
            import logging
            logging.getLogger("crm_core.services.users").warning(
                "Reusing existing client '%s' (use --city to make this explicit)",
                name,
            )
            return User(*rows[0])
        if len(rows) > 1:
            raise ValueError(
                f"Multiple users named '{name}' exist ({len(rows)}). "
                f"Specify --city to disambiguate."
            )

    today = date.today().isoformat()
    user_id = conn.execute("SELECT nextval('seq_user_id')").fetchone()[0]
    conn.execute(
        "INSERT INTO users (id, name, city, created_at) VALUES (?, ?, ?, ?)",
        [user_id, name, city, today],
    )
    return User(user_id, name, city)


class UserService:
    def __init__(self, db):
        self.db = db

    def list_users(
        self,
        page: int = 1,
        page_size: int = 20,
        search: Optional[str] = None,
    ) -> tuple[List[Dict[str, Any]], int]:
        """List users with pagination and search."""
        offset = (page - 1) * page_size

        where_clauses = []
        params = []

        if search and search.strip():
            where_clauses.append("(contains(lower(name), ?) OR contains(lower(COALESCE(email, '')), ?) OR contains(lower(COALESCE(city, '')), ?) OR CAST(id AS VARCHAR) = ?)")
            term = search.strip().lower()
            params.extend([term, term, term, term.lstrip("#")])

        where_sql = " WHERE " + " AND ".join(where_clauses) if where_clauses else ""

        # Get total count
        total = self.db.execute(f"""
            SELECT COUNT(*) FROM users{where_sql}
        """, params).fetchone()[0] or 0

        # Get items
        rows = self.db.execute(f"""
            SELECT id, name, city, state, country, address, postal_code,
                   email, phone, contact, created_at
            FROM users{where_sql}
            ORDER BY name, id
            LIMIT ? OFFSET ?
        """, params + [page_size, offset]).fetchall()

        users = []
        for row in rows:
            users.append({
                "id": row[0],
                "name": row[1],
                "city": row[2],
                "state": row[3],
                "country": row[4],
                "address": row[5],
                "postal_code": row[6],
                "email": row[7],
                "phone": row[8],
                "contact": row[9],
                "created_at": row[10],
            })

        return users, total

    def search_users(self, q: str, limit: int = 10) -> List[Dict[str, Any]]:
        """Search client names and emails for autocomplete."""
        rows = self.db.execute("""
            SELECT id, name, city, email
            FROM users
            WHERE name ILIKE ? OR email ILIKE ?
            ORDER BY name, id
            LIMIT ?
        """, [f"%{q}%", f"%{q}%", limit]).fetchall()

        return [
            {"id": r[0], "name": r[1], "city": r[2], "email": r[3]}
            for r in rows
        ]

    @serialized_identity_write
    def create_user(
        self,
        name: str,
        city: Optional[str] = None,
        state: Optional[str] = None,
        country: str = "USA",
        address: Optional[str] = None,
        postal_code: Optional[str] = None,
        email: Optional[str] = None,
        phone: Optional[str] = None,
        contact: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Create a new user/client."""
        name = normalize_name(name)
        email = normalize_email(email)
        self._check_email(email)

        today = date.today().isoformat()
        user_id = self.db.execute("SELECT nextval('seq_user_id')").fetchone()[0]
        self.db.execute("""
            INSERT INTO users (id, name, city, state, country, address, postal_code, email, phone, contact, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, [user_id, name, city, state, country, address, postal_code, email, phone, contact, today])

        return self.get_user(user_id)

    def get_user(self, user_id: int) -> Optional[Dict[str, Any]]:
        """Get a user by ID."""
        row = self.db.execute("""
            SELECT id, name, city, state, country, address, postal_code,
                   email, phone, contact, created_at
            FROM users WHERE id = ?
        """, [user_id]).fetchone()

        if not row:
            return None

        return {
            "id": row[0],
            "name": row[1],
            "city": row[2],
            "state": row[3],
            "country": row[4],
            "address": row[5],
            "postal_code": row[6],
            "email": row[7],
            "phone": row[8],
            "contact": row[9],
            "created_at": row[10],
        }

    def _check_email(self, email, user_id=None):
        if email is None:
            return
        row = self.db.execute(
            "SELECT id FROM users WHERE lower(trim(email)) = ? AND (? IS NULL OR id != ?)",
            [email, user_id, user_id],
        ).fetchone()
        if row:
            raise DuplicateEmailError(f"Email already belongs to client #{row[0]}")

    @serialized_identity_write
    def update_user(self, user_id: int, **kwargs) -> Optional[Dict[str, Any]]:
        """Update explicitly supplied fields; optional fields may be cleared."""
        if self.get_user(user_id) is None:
            return None
        allowed_fields = {"name", "city", "state", "country", "address", "postal_code", "email", "phone", "contact"}
        updates = {k: v for k, v in kwargs.items() if k in allowed_fields}
        if "name" in updates:
            updates["name"] = normalize_name(updates["name"])
        if "country" in updates and updates["country"] is None:
            raise ValueError("Country cannot be null")
        if "email" in updates:
            updates["email"] = normalize_email(updates["email"])
            self._check_email(updates["email"], user_id)
        if updates:
            set_clause = ", ".join(f"{k} = ?" for k in updates)
            self.db.execute(f"UPDATE users SET {set_clause} WHERE id = ?", list(updates.values()) + [user_id])
        return self.get_user(user_id)


# Module-level functions for CLI compatibility
def list_users() -> list:
    """List all users (CLI compatibility)."""
    from crm_core.db import get_db
    service = UserService(get_db())
    users_dict, _ = service.list_users(page=1, page_size=1000)
    return [User(**u) for u in users_dict]


def get_user(user_id: int):
    """Get user by ID (CLI compatibility)."""
    from crm_core.db import get_db
    service = UserService(get_db())
    u = service.get_user(user_id)
    return User(**u) if u else None


def update_user(user_id: int, **kwargs):
    """Update user (CLI compatibility)."""
    from crm_core.db import get_db
    service = UserService(get_db())
    u = service.update_user(user_id, **kwargs)
    return User(**u) if u else None