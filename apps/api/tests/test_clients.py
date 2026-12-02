from fastapi.testclient import TestClient
from crm_api.main import app


def test_client_create_edit_and_read(db):
    with TestClient(app) as client:
        response = client.post("/api/v1/users", json={"name": "New client", "email": "before@example.com"})
        assert response.status_code == 201, response.text
        user_id = response.json()["id"]
        assert db.execute("SELECT name FROM users WHERE id = ?", [user_id]).fetchone() == ("New client",)
        response = client.patch(f"/api/v1/users/{user_id}", json={"name": "Updated client", "email": "after@example.com"})
        assert response.status_code == 200, response.text
        assert response.json()["email"] == "after@example.com"
        assert db.execute("SELECT name, email FROM users WHERE id = ?", [user_id]).fetchone() == ("Updated client", "after@example.com")
        items = client.get("/api/v1/users").json()["items"]
        assert len(items) == 1
        assert items[0]["name"] == "Updated client"
        assert client.get(f"/api/v1/users/{user_id}").json()["email"] == "after@example.com"
        assert db.execute("SELECT count(*) FROM job_events").fetchone()[0] == 0


def test_invalid_client_does_not_write(db):
    with TestClient(app) as client:
        assert client.post("/api/v1/users", json={"name": ""}).status_code == 422
        assert client.patch("/api/v1/users/999", json={"name": "Missing"}).status_code == 404
    assert db.execute("SELECT count(*) FROM users").fetchone()[0] == 0


def test_client_identity_and_nullable_contact_fields(db):
    with TestClient(app) as client:
        first = client.post('/api/v1/users', json={'name': 'Same Name', 'email': '  PERSON@EXAMPLE.COM '})
        assert first.status_code == 201, first.text
        first = first.json()
        assert first['email'] == 'person@example.com'
        second = client.post('/api/v1/users', json={'name': 'Same Name', 'email': 'other@example.com'}).json()
        assert second['id'] != first['id']
        for _ in range(2):
            assert client.post('/api/v1/users', json={'name': 'Same Name'}).status_code == 201
        assert client.post('/api/v1/users', json={'name': 'Different Name', 'email': 'PERSON@example.com'}).status_code == 409
        assert client.patch(f"/api/v1/users/{second['id']}", json={'email': 'Person@Example.com'}).status_code == 409
        assert client.get(f"/api/v1/users/{second['id']}").json()['email'] == 'other@example.com'
        assert client.patch(f"/api/v1/users/{first['id']}", json={'email': 'PERSON@example.com'}).status_code == 200
        cleared = client.patch(f"/api/v1/users/{first['id']}", json={'email': None, 'phone': None})
        assert cleared.status_code == 200 and cleared.json()['email'] is None
        assert client.post('/api/v1/users', json={'name': '  '}).status_code == 422
        assert client.post('/api/v1/users', json={'name': 'Valid', 'email': 'broken'}).status_code == 422


def test_job_links_to_client_id_and_updates_persist(db):
    with TestClient(app) as client:
        first = client.post('/api/v1/users', json={'name': 'Same Name', 'city': 'Same City'}).json()
        second = client.post('/api/v1/users', json={'name': 'Same Name', 'city': 'Same City'}).json()
        assert client.post('/api/v1/jobs', json={'client': 'Same Name', 'city': 'Same City', 'title': 'Ambiguous'}).status_code == 422
        result = client.post('/api/v1/jobs', json={'user_id': second['id'], 'client': 'Stale display name', 'title': 'Original'})
        assert result.status_code == 201, result.text
        job = result.json()
        assert job['user_id'] == second['id'] and job['client'] == 'Same Name'
        response = client.patch(f"/api/v1/jobs/{job['id']}", json={'user_id': second['id'], 'title': 'Changed', 'pay': '12.50', 'status': 'PROPOSED'})
        assert response.status_code == 200, response.text
        assert response.json()['user_id'] == second['id'] and response.json()['title'] == 'Changed'
        assert db.execute('SELECT user_id, title, pay FROM jobs WHERE id=?', [job['id']]).fetchone() == (second['id'], 'Changed', '12.50')
        assert client.patch(f"/api/v1/jobs/{job['id']}", json={'user_id': first['id']}).status_code == 409
        assert client.post(f"/api/v1/jobs/{job['id']}/status", json={'status': 'DENIED'}).status_code == 200
        assert client.post(f"/api/v1/jobs/{job['id']}/status", json={'status': 'PROPOSED'}).status_code == 400


def test_referenced_client_can_be_renamed_and_contact_edited(db):
    with TestClient(app) as client:
        person = client.post('/api/v1/users', json={'name': 'Before'}).json()
        job = client.post('/api/v1/jobs', json={'user_id': person['id'], 'title': 'Work'}).json()
        response = client.patch(f"/api/v1/users/{person['id']}", json={'name': 'After', 'email': 'new@example.com', 'city': 'City'})
        assert response.status_code == 200, response.text
        assert response.json()['id'] == person['id']
        assert client.get(f"/api/v1/jobs/{job['id']}").json()['client'] == 'After'
        assert client.patch(f"/api/v1/users/{person['id']}", json={'id': 999}).status_code == 422


def test_concurrent_duplicate_email_creates_only_one_client(db):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier
    from crm_core.db import get_db
    from crm_core.services.users import UserService, DuplicateEmailError

    barrier = Barrier(4)
    def create(index):
        conn = get_db()
        try:
            barrier.wait(timeout=5)
            try:
                return UserService(conn).create_user(name=f"Client {index}", email="same@example.com")["id"]
            except DuplicateEmailError:
                return None
        finally:
            conn.close()
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(create, range(4)))
    assert len([result for result in results if result is not None]) == 1
    assert db.execute("SELECT count(*) FROM users WHERE email='same@example.com'").fetchone()[0] == 1


def test_job_history_is_once_per_transition_and_pay_is_validated(db):
    import json
    from pathlib import Path
    with TestClient(app) as client:
        assert client.post('/api/v1/jobs', json={'client': 'C', 'title': 'T', 'pay': 'garbage'}).status_code == 422
        assert db.execute('SELECT count(*) FROM users').fetchone()[0] == 0
        job = client.post('/api/v1/jobs', json={'client': 'C', 'title': 'T'}).json()
        job_id = job['id']
        assert client.patch(f'/api/v1/jobs/{job_id}', json={'pay': '12.3.4'}).status_code == 422
        assert client.patch(f'/api/v1/jobs/{job_id}', json={'pay': '-1'}).status_code == 422
        for _ in range(2):
            assert client.post(f'/api/v1/jobs/{job_id}/status', json={'status': 'PROPOSED'}).status_code == 200
        for _ in range(2):
            assert client.delete(f'/api/v1/jobs/{job_id}').status_code == 204
        assert db.execute('SELECT kind FROM job_events WHERE job_id=? ORDER BY id', [job_id]).fetchall() == [('APPLIED',), ('PROPOSED',), ('DENIED',)]
        assert json.loads((Path(job['folder_path']) / 'info.json').read_text())['status'] == 'DENIED'


def test_manual_financial_status_requires_invoices_and_payments(db):
    with TestClient(app) as client:
        job = client.post('/api/v1/jobs', json={'client': 'C', 'title': 'Original'}).json()
        job_id = job['id']
        for status in ('PROPOSED', 'ACCEPTED', 'COMPLETED'):
            assert client.post(f'/api/v1/jobs/{job_id}/status', json={'status': status}).status_code == 200
        assert client.patch(f'/api/v1/jobs/{job_id}', json={'status': 'INVOICED', 'title': 'Should not persist'}).status_code == 422
        assert client.post(f'/api/v1/jobs/{job_id}/status', json={'status': 'PAID'}).status_code == 422
        persisted = client.get(f'/api/v1/jobs/{job_id}').json()
        assert persisted['status'] == 'COMPLETED' and persisted['title'] == 'Original'
