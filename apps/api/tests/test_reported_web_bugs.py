from fastapi.testclient import TestClient
from crm_api.main import app
from crm_core.services.meetings import add_meeting

def test_edit_job_after_invoice_preserves_client_and_ledger():
    with TestClient(app) as client:
        user = client.post("/api/v1/users", json={"name": "Jane Doe"}).json()
        job = client.post("/api/v1/jobs", json={"user_id": user["id"], "title": "Portfolio", "pay": "0"}).json()
        invoice = client.post(f"/api/v1/jobs/{job['id']}/invoices", json={"amount": "100"}).json()
        response = client.patch(f"/api/v1/jobs/{job['id']}", json={"title": "Updated portfolio", "url": "", "pay": "0"})
        assert response.status_code == 200, response.text
        assert response.json()["title"] == "Updated portfolio"
        assert response.json()["user_id"] == user["id"]
        refreshed = client.get(f"/api/v1/jobs/{job['id']}/invoices/{invoice['seq']}").json()
        assert refreshed["balance"] == "100.00"

def test_search_treats_input_as_literal_and_matches_city_or_id():
    with TestClient(app) as client:
        user = client.post("/api/v1/users", json={"name": "Jane Doe", "city": "Dallas", "email": "jane@example.com"}).json()
        for search in [" Jane ", "DALLAS", f"#{user['id']}", "jane@example.com"]:
            response = client.get("/api/v1/users", params={"search": search})
            assert response.status_code == 200
            assert [item["id"] for item in response.json()["items"]] == [user["id"]]
        assert client.get("/api/v1/users", params={"search": "%"}).json()["items"] == []

def test_active_pipeline_transition_and_job_message_filter():
    with TestClient(app) as client:
        job = client.post("/api/v1/jobs", json={"client": "Acme", "title": "Project"}).json()
        other = client.post("/api/v1/jobs", json={"client": "Beta", "title": "Other"}).json()
        for status in ["PROPOSED", "ACCEPTED", "ACTIVE", "COMPLETED"]:
            response = client.post(f"/api/v1/jobs/{job['id']}/status", json={"status": status})
            assert response.status_code == 200, response.text
        add_meeting(job["id"], "2026-08-31", "09:00", "Phone call", "Approved scope")
        add_meeting(other["id"], "2026-08-31", "10:00", "Other client", "Private to other job")
        response = client.get("/api/v1/meetings", params={"job_id": job["id"]})
        assert response.status_code == 200, response.text
        assert [item["notes"] for item in response.json()["items"]] == ["Approved scope"]
