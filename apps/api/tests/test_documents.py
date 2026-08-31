"""Exercise real document generation, download, and lifecycle history."""
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from crm_api.main import app
from crm_core.services.jobs import add_job, get_job, update_job_status

client = TestClient(app)


@pytest.mark.parametrize(('kind', 'status'), [('proposal', 'PROPOSED'), ('contract', 'ACCEPTED')])
def test_document_generate_download_and_regenerate(db, kind, status):
    job_id, folder = add_job('Document client', 'Build and handoff', pay='1200')
    url = f'/api/v1/documents/jobs/{job_id}/{kind}'
    assert client.get(url + '/download').status_code == 404
    before = db.execute('SELECT COUNT(*) FROM job_events').fetchone()[0]
    result = client.post(url, json={'extra_notes': 'Include documentation.'})
    assert result.status_code == 200, result.text
    assert result.json()['filename'] == f'{kind}.pdf'
    assert get_job(job_id).status == status
    event = db.execute('SELECT kind, doc_path FROM job_events ORDER BY id DESC LIMIT 1').fetchone()
    assert event == (status, str(Path(folder) / f'{kind}.pdf'))
    assert db.execute('SELECT COUNT(*) FROM job_events').fetchone()[0] == before + 1
    download = client.get(url + '/download')
    assert download.status_code == 200
    assert download.headers['content-type'] == 'application/pdf'
    assert download.content.startswith(b'%PDF-')
    assert download.content == Path(result.json()['path']).read_bytes()
    update_job_status(job_id, 'COMPLETED')
    assert client.post(url, json={}).status_code == 200
    assert get_job(job_id).status == 'COMPLETED'


@pytest.mark.parametrize('kind', ['proposal', 'contract'])
def test_documents_missing_job(kind):
    url = f'/api/v1/documents/jobs/999/{kind}'
    assert client.post(url, json={}).status_code == 404
    assert client.get(url + '/download').status_code == 404
