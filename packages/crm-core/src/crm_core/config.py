"""Runtime configuration: paths, constants, and logging setup."""

from __future__ import annotations

import logging
import os
import sys
from pathlib import Path

def _project_root() -> Path:
    # Works for both source and virtualenv installs inside this checkout.
    for parent in Path(__file__).resolve().parents:
        if (parent / "pnpm-workspace.yaml").is_file() and (parent / "packages/crm-core").is_dir():
            return parent
    return Path.home() / ".crm"


PROJECT_ROOT: Path = _project_root()

# Optional env override: point CRM_STATE_DIR at a scratch directory to keep
# commands/tests off the real state (data/, jobs/, logs/). Fetch via the
# :func:`state_dir` helper rather than using the module globals if you need
# the resolved value after an override has been applied at runtime.
def _state_root() -> Path:
    env = os.environ.get("CRM_STATE_DIR")
    if not env:
        return PROJECT_ROOT
    path = Path(env).expanduser()
    return (path if path.is_absolute() else PROJECT_ROOT / path).resolve()


def state_dir() -> Path:
    """Get the state directory, reading CRM_STATE_DIR at call time."""
    return _state_root()


def data_dir() -> Path:
    return state_dir() / "data"


def jobs_dir() -> Path:
    return state_dir() / "jobs"


def log_dir() -> Path:
    return state_dir() / "logs"


def log_path() -> Path:
    return log_dir() / "crm.log"


def db_path() -> Path:
    return data_dir() / "crm.db"


# Backwards-compatible module globals (evaluated at import time)
STATE_DIR: Path = _state_root()
DATA_DIR: Path = STATE_DIR / "data"
JOBS_DIR: Path = STATE_DIR / "jobs"
LOG_DIR: Path = STATE_DIR / "logs"
LOG_PATH: Path = LOG_DIR / "crm.log"
DB_PATH: Path = DATA_DIR / "crm.db"

DEFAULT_JOB_STATUS: str = "APPLIED"
DEFAULT_INVOICE_STATUS: str = "SENT"
FOLLOWUP_DAYS: int = 7
INVOICE_DUE_DAYS: int = 14

LOGGER_NAME: str = "crm"

# The "From:" identity on invoice PDFs (the template that inspired the renderer
# has a sender block). Defaults are blank — every field is overridable via a
# CRM_SENDER_* env var (name/address/city/state/country), mirroring the
# CRM_STATE_DIR override pattern. The renderer tolerates missing fields, so a
# fresh install just prints an empty "From:" rather than "None". Fill these in
# once (via env, a shell rc, or editing the defaults below) and every invoice
# carries your details.
def _sender() -> dict[str, str]:
    return {
        "name": os.environ.get("CRM_SENDER_NAME", "PK Technology LLC"),
        "address": os.environ.get("CRM_SENDER_ADDRESS", "123 Main St"),
        "city": os.environ.get("CRM_SENDER_CITY", "Anytown"),
        "state": os.environ.get("CRM_SENDER_STATE", "CA"),
        "country": os.environ.get("CRM_SENDER_COUNTRY", "USA"),
    }


SENDER: dict[str, str] = _sender()

# Bump when the schema shape changes in a way old data can't satisfy (e.g. the
# invoices table moving from a global single-column id to a per-job (job_id, seq)
# composite key). On a version mismatch, get_db() backs up the existing file and
# re-creates the schema fresh rather than silently keeping a stale layout. See
# db.py. Add 1 per breaking change; never reorder existing values.
SCHEMA_VERSION: int = 4


def ensure_dirs() -> None:
    """Create the runtime data and log directories on first use."""
    data_dir().mkdir(parents=True, exist_ok=True)
    jobs_dir().mkdir(parents=True, exist_ok=True)
    log_dir().mkdir(parents=True, exist_ok=True)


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
