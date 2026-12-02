"""Shared pytest fixtures: isolate CRM state (DB, jobs/, logs/) to a tmp dir
so tests never touch the project's real data/.

The existing tests monkeypatch ``cfg.DB_PATH`` only, which left ``JOBS_DIR``
pointing at the project tree and leaked real job folders on every run. This
conftest redirects the full state root via ``CRM_STATE_DIR`` + rebinds the
config globals every test, so add_job / get_db / setup_logging all resolve
under the per-test tmp directory.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest


@pytest.fixture(autouse=True)
def isolated_state(tmp_path, monkeypatch):
    """Point every CRM state path at a per-test tmp directory.

    Sets ``CRM_STATE_DIR`` (read at config import via :func:`_state_root`) and
    also rebinds the module globals ``DB_PATH`` / ``JOBS_DIR`` / ``DATA_DIR`` /
    ``LOG_DIR`` / ``LOG_PATH`` so config consumers that captured them already
    (and ``os.path.join(str(JOBS_DIR), ...)`` in add_job) land under tmp too.
    """
    state = tmp_path / "state"
    (state / "data").mkdir(parents=True, exist_ok=True)
    (state / "jobs").mkdir(parents=True, exist_ok=True)
    (state / "logs").mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("CRM_STATE_DIR", str(state))

    import crm_core.config as cfg

    monkeypatch.setattr(cfg, "STATE_DIR", state)
    monkeypatch.setattr(cfg, "DATA_DIR", state / "data")
    monkeypatch.setattr(cfg, "JOBS_DIR", state / "jobs")
    monkeypatch.setattr(cfg, "LOG_DIR", state / "logs")
    monkeypatch.setattr(cfg, "LOG_PATH", state / "logs" / "crm.log")
    monkeypatch.setattr(cfg, "DB_PATH", state / "data" / "test.db")
    yield


@pytest.fixture
def db():
    """A fresh DuckDB connection against the isolated test database."""
    from crm_core.db import get_db

    return get_db()
