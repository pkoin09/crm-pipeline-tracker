"""User (client) profile business logic.

A user is a client profile — the thing a job belongs to. The (name, city) pair
is the disambiguation key that lets same-named clients coexist (two "Jane Doe"s
from different cities are distinct users), and the full address/contact fields
live here so invoice PDFs can render a proper To: block.

See FEAT-USERS in TODO.md.
"""

import logging

from crm.db import get_db
from crm.models import User

log = logging.getLogger(__name__)

# Fields that ``update_user`` accepts as keyword arguments. Keeps the update
# surface explicit rather than accepting arbitrary keys.
_UPDATABLE_FIELDS = (
    "name",
    "city",
    "state",
    "country",
    "address",
    "postal_code",
    "email",
    "phone",
    "contact",
)


def get_user(user_id: int) -> User | None:
    """Fetch a single user by id, or None."""
    conn = get_db()
    row = conn.execute(
        "SELECT id, name, city, state, country, address, postal_code, "
        "email, phone, contact, created_at FROM users WHERE id = ?",
        [user_id],
    ).fetchone()
    return User(*row) if row else None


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
    else:
        rows = conn.execute(
            "SELECT id, name, city, state, country, address, postal_code, "
            "email, phone, contact, created_at FROM users WHERE name = ?",
            [name],
        ).fetchall()
        if len(rows) > 1:
            raise ValueError(
                f"{len(rows)} users named {name!r} exist — specify --city to "
                f"disambiguate."
            )
        row = rows[0] if rows else None

    if row:
        user = User(*row)
        log.debug("Reused existing user #%s (%s, %s)", user.id, user.name, user.city)
        # Silent-merge guard: matching on name alone (city is None) can fuse two
        # genuinely different same-named clients into one record. Warn so the
        # operator knows an identity was reused and can disambiguate with --city.
        if city is None:
            log.warning(
                "Reusing existing client %r (#%s, city=%r); to add a distinct "
                "same-named client, pass --city to disambiguate.",
                user.name, user.id, user.city,
            )
        return user

    # No existing user: create one.
    user_id = conn.execute("SELECT nextval('seq_user_id')").fetchone()[0]
    conn.execute(
        "INSERT INTO users (id, name, city, state, country) VALUES (?, ?, ?, ?, ?)",
        [user_id, name, city, None, "USA"],
    )
    log.info("Created user #%s (%s, %s)", user_id, name, city)
    return User(
        id=user_id,
        name=name,
        city=city,
        state=None,
        country="USA",
    )


def list_users() -> list[User]:
    """Return all users ordered by id."""
    conn = get_db()
    rows = conn.execute(
        "SELECT id, name, city, state, country, address, postal_code, "
        "email, phone, contact, created_at FROM users ORDER BY id"
    ).fetchall()
    return [User(*r) for r in rows]


def update_user(user_id: int, **fields) -> User | None:
    """Update one or more profile fields on a user; return the updated record.

    Only the fields in :data:`_UPDATABLE_FIELDS` are accepted. Unknown keys
    raise ``ValueError``. Returns ``None`` if the user doesn't exist.
    """
    bad = set(fields) - set(_UPDATABLE_FIELDS)
    if bad:
        raise ValueError(f"unknown user field(s): {', '.join(sorted(bad))}")

    if not fields:
        return get_user(user_id)

    conn = get_db()
    if not conn.execute("SELECT 1 FROM users WHERE id = ?", [user_id]).fetchone():
        log.warning("update_user: user #%s not found", user_id)
        return None

    assignments = ", ".join(f"{f} = ?" for f in fields)
    params = list(fields.values()) + [user_id]
    conn.execute(f"UPDATE users SET {assignments} WHERE id = ?", params)
    log.info("Updated user #%s: %s", user_id, ", ".join(fields))
    return get_user(user_id)
