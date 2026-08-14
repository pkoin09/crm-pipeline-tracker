"""Runtime configuration: paths, constants, and logging setup."""

from __future__ import annotations

import logging
import sys
from pathlib import Path

# src/crm/config.py -> parents[2] is the project root (where pyproject.toml lives)
PROJECT_ROOT: Path = Path(__file__).resolve().parents[2]

DATA_DIR: Path = PROJECT_ROOT / "data"
JOBS_DIR: Path = PROJECT_ROOT / "jobs"
LOG_DIR: Path = PROJECT_ROOT / "logs"
LOG_PATH: Path = LOG_DIR / "crm.log"
DB_PATH: Path = DATA_DIR / "crm.db"

DEFAULT_JOB_STATUS: str = "APPLIED"
DEFAULT_INVOICE_STATUS: str = "SENT"
FOLLOWUP_DAYS: int = 7
INVOICE_DUE_DAYS: int = 14

LOGGER_NAME: str = "crm"


def ensure_dirs() -> None:
    """Create the runtime data and log directories on first use."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    JOBS_DIR.mkdir(parents=True, exist_ok=True)
    LOG_DIR.mkdir(parents=True, exist_ok=True)


def setup_logging(level: str | None = None) -> logging.Logger:
    """Configure console + file logging. Safe to call multiple times.

    Defaults to INFO; everything goes to logs/crm.log, warnings+ also to stderr.
    """
    ensure_dirs()
    if level is None:
        level = "INFO"
    numeric_level = getattr(logging, level.upper(), logging.INFO)

    root = logging.getLogger()
    root.setLevel(numeric_level)

    # Avoid duplicate handlers on repeated calls (e.g. tests / re-invocation).
    if not root.handlers:
        formatter = logging.Formatter(
            "%(asctime)s  %(levelname)-7s  %(name)s: %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )

        console = logging.StreamHandler(sys.stderr)
        console.setLevel(logging.WARNING)
        console.setFormatter(formatter)
        root.addHandler(console)

        file_handler = logging.FileHandler(LOG_PATH)
        file_handler.setLevel(numeric_level)
        file_handler.setFormatter(formatter)
        root.addHandler(file_handler)

    logging.getLogger(LOGGER_NAME).setLevel(numeric_level)
    return logging.getLogger(LOGGER_NAME)
