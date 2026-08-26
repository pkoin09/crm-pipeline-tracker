"""User/Client service."""

from typing import List, Dict, Any, Optional
from datetime import date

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
    conn = get_db()
    if city is not None:
        row = conn.execute(
            "SELECT id, name, city, state, country, address, postal_code, "
            "email, phone, contact, created_at FROM users "
            "WHERE name = ? AND city = ?",
            [name, city],
        ).fetchone()
        if row:
            return User(*row)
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

        if search:
            where_clauses.append("(name LIKE ? OR email LIKE ?)")
            params.extend([f"%{search}%", f"%{search}%"])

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
            ORDER BY name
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
        """Search users by name for autocomplete."""
        rows = self.db.execute("""
            SELECT id, name, city, email
            FROM users
            WHERE name LIKE ?
            ORDER BY name
            LIMIT ?
        """, [f"%{q}%", limit]).fetchall()

        return [
            {"id": r[0], "name": r[1], "city": r[2], "email": r[3]}
            for r in rows
        ]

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
        # Check for duplicate name + city
        existing = self.db.execute(
            "SELECT id FROM users WHERE name = ? AND (city = ? OR (city IS NULL AND ? IS NULL))",
            [name, city, city]
        ).fetchone()

        if existing:
            # Check if there are multiple with same name
            count = self.db.execute(
                "SELECT COUNT(*) FROM users WHERE name = ?", [name]
            ).fetchone()[0]
            if count > 1:
                raise ValueError(f"Multiple clients named '{name}' found ({count}). Please specify city.")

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

    def update_user(self, user_id: int, **kwargs) -> Optional[Dict[str, Any]]:
        """Update a user."""
        allowed_fields = {"name", "city", "state", "country", "address", "postal_code", "email", "phone", "contact"}
        updates = {k: v for k, v in kwargs.items() if k in allowed_fields and v is not None}

        if not updates:
            return self.get_user(user_id)

        set_clause = ", ".join([f"{k} = ?" for k in updates])
        params = list(updates.values()) + [user_id]

        self.db.execute(f"UPDATE users SET {set_clause} WHERE id = ?", params)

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