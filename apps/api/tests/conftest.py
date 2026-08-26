"""Shared pytest fixtures for API tests: isolate CRM state (DB, jobs/, logs/) to a tmp dir."""

from __future__ import annotations

import os
from pathlib import Path

import pytest


@pytest.fixture(autouse=True)
def isolated_state(tmp_path, monkeypatch):
    """Point every CRM state path at a per-test tmp directory."""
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