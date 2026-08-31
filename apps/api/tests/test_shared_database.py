"""CLI and API must read and write the same isolated database."""

from fastapi.testclient import TestClient
import subprocess
from pathlib import Path

from crm_core import config
from crm_api.core.database import get_db_path
from crm_api.main import app


def test_cli_and_api_share_records():
    assert get_db_path() == config.db_path()
    python = Path(__file__).resolve().parents[3] / ".venv/bin/python"
    def run_cli(*args):
        return subprocess.run([str(python), "-m", "crm_core", *args],
                              capture_output=True, text=True, check=True).stdout
    run_cli("add", "CLI Client", "CLI-created job")
    with TestClient(app) as client:
        response = client.get("/api/v1/jobs")
        assert response.status_code == 200
        assert response.json()["items"][0]["title"] == "CLI-created job"
        response = client.post("/api/v1/jobs", json={
            "client": "API Client", "title": "API-created job"
        })
        assert response.status_code == 201, response.text
    output = run_cli("ls")
    assert "CLI-created job" in output
    assert "API-created job" in output
