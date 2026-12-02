"""API tests."""

import pytest
from fastapi.testclient import TestClient
from crm_api.main import app

client = TestClient(app)


def test_health_check():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_openapi_docs():
    response = client.get("/docs")
    assert response.status_code == 200


def test_jobs_list():
    response = client.get("/api/v1/jobs")
    assert response.status_code == 200
    data = response.json()
    assert "items" in data
    assert "total" in data


def test_invoices_list():
    response = client.get("/api/v1/invoices")
    assert response.status_code == 200
    data = response.json()
    assert "items" in data
    assert "total" in data


def test_users_list():
    response = client.get("/api/v1/users")
    assert response.status_code == 200
    data = response.json()
    assert "items" in data
    assert "total" in data


def test_dashboard():
    response = client.get("/api/v1/dashboard")
    assert response.status_code == 200
    data = response.json()
    assert "stats" in data
    assert "pipeline" in data
    assert "revenue" in data