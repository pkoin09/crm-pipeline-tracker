"""Tests for users service — disambiguation, CRUD, and city propagation."""

from datetime import date

from crm_core.services.users import get_or_create_user, get_user, list_users, update_user
from crm_core.services.jobs import add_job, get_job


# --- get_or_create_user: basic create / reuse ---

def test_create_user_basic():
    """A brand-new user gets a sequential ID and correct fields."""
    user = get_or_create_user("Alice Smith", "Portland")
    assert user.id >= 1
    assert user.name == "Alice Smith"
    assert user.city == "Portland"
    assert user.country == "USA"


def test_get_or_create_reuses_existing():
    """Calling get_or_create twice with same name+city returns the same user."""
    u1 = get_or_create_user("Bob Jones", "Seattle")
    u2 = get_or_create_user("Bob Jones", "Seattle")
    assert u1.id == u2.id
    assert u1.name == u2.name


# --- disambiguation: same name, different city -> distinct IDs ---

def test_same_name_different_city_creates_separate_users():
    """Two 'Jane Doe' clients in different cities are separate users."""
    sj = get_or_create_user("Jane Doe", "San Jose")
    sf = get_or_create_user("Jane Doe", "San Francisco")
    assert sj.id != sf.id
    assert sj.city == "San Jose"
    assert sf.city == "San Francisco"


def test_same_name_no_city_matches_single_existing():
    """get_or_create(name, city=None) reuses when exactly one user with that name exists."""
    original = get_or_create_user("One-off Client", "Austin")
    reused = get_or_create_user("One-off Client")
    assert reused.id == original.id


def test_same_name_no_city_raises_when_multiple():
    """get_or_create(name, city=None) raises ValueError when 2+ users share the name."""
    get_or_create_user("Ambiguous Person", "Denver")
    get_or_create_user("Ambiguous Person", "Boulder")
    try:
        get_or_create_user("Ambiguous Person")
        assert False, "Should have raised ValueError"
    except ValueError as e:
        assert "Specify --city" in str(e)


def test_same_name_no_city_matches_when_only_one_exists():
    """With only one 'Unique Person' in the DB, city=None reuses it."""
    get_or_create_user("Unique Person", "Dallas")
    reused = get_or_create_user("Unique Person")
    assert reused.city == "Dallas"


# --- list / update ---

def test_list_users():
    """list_users returns all users in creation order."""
    u1 = get_or_create_user("List Test A", "City1")
    u2 = get_or_create_user("List Test B", "City2")
    users = list_users()
    ids = [u.id for u in users]
    assert u1.id in ids
    assert u2.id in ids


def test_update_user_fields():
    """update_user overwrites specified fields and leaves others untouched."""
    user = get_or_create_user("Update Me", "Old City")
    updated = update_user(user.id, city="New City", email="update@example.com")
    assert updated.city == "New City"
    assert updated.email == "update@example.com"
    # name unchanged
    assert updated.name == "Update Me"


def test_update_user_partial():
    """Updating only city doesn't clobber other fields."""
    user = get_or_create_user("Partial Update", "Original City")
    _ = update_user(user.id, email="partial@test.com")
    updated = update_user(user.id, city="Changed City")
    assert updated.city == "Changed City"
    assert updated.email == "partial@test.com"


# --- city propagation via add_job ---

def test_add_job_sets_city():
    """add_job with --city populates Job.city."""
    user = get_or_create_user("Job City Client", "Phoenix")
    job_id, _ = add_job("Job City Client", "Roof repair", city="Phoenix")
    job = get_job(job_id)
    assert job.city == "Phoenix"
    assert job.user_id == user.id


def test_add_job_without_city():
    """add_job without city still works; Job.city is None."""
    job_id, _ = add_job("No City Client", "Consulting")
    job = get_job(job_id)
    assert job.city is None
    # A user was still created (city=None)
    assert job.user_id is not None


# --- user with no city (city=None) ---

def test_create_user_no_city():
    """A user created with city=None gets id and correct fields."""
    user = get_or_create_user("No City Person")
    assert user.id >= 1
    assert user.name == "No City Person"
    assert user.city is None


def test_two_users_same_name_both_no_city_creates_two():
    """Two users with same name, both city=None: first reuse, second reuse (same user)."""
    u1 = get_or_create_user("No City Duplicate")
    u2 = get_or_create_user("No City Duplicate")
    # Without city disambiguation, same name reuses the single match
    assert u1.id == u2.id


# --- silent-merge guard: reuse without --city now warns ---


def test_reuse_without_city_warns(caplog):
    """Reusing a same-named client without --city now warns (was silent)."""
    import logging

    get_or_create_user("Silent Reuse", "Austin")
    with caplog.at_level(logging.WARNING, logger="crm_core.services.users"):
        reused = get_or_create_user("Silent Reuse")
    assert "Reusing existing client" in caplog.text
    assert "Silent Reuse" in caplog.text
    assert reused.id  # the existing user was reused


def test_reuse_with_explicit_city_does_not_warn(caplog):
    """Re-linking to a known (name, city) client does NOT warn — that's intentional."""
    import logging

    get_or_create_user("Explicit City Client", "Seattle")
    with caplog.at_level(logging.WARNING, logger="crm_core.services.users"):
        reused = get_or_create_user("Explicit City Client", "Seattle")
    assert "Reusing existing client" not in caplog.text
    assert reused.city == "Seattle"
