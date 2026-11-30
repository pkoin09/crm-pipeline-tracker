"""Exercise real shared ledger and PDF rendering through HTTP, not mocked data."""
from datetime import date, timedelta
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from crm_api.main import app
from crm_core.services.jobs import add_job


def test_invoice_create_list_payment_refund_and_pdf(db, tmp_path):
    job_id = add_job("Invoice Client", "Website", "", "1200")[0]
    url = f"/api/v1/jobs/{job_id}/invoices"
    with TestClient(app) as client:
        response = client.post(url, json={"amount": "$1,200.00", "installments": 3,
                                         "first_due": (date.today() + timedelta(days=7)).isoformat(),
                                         "memo": "Design & development <phase one>"})
        assert response.status_code == 201, response.text
        invoice = response.json()
        assert invoice["seq"] == 1
        assert invoice["total"] == invoice["balance"] == "1200.00"
        assert invoice["payments"] == []
        assert invoice["status"] == "SENT"
        assert db.execute("SELECT status FROM jobs WHERE id=?", [job_id]).fetchone()[0] == "INVOICED"
        assert db.execute("SELECT count(*) FROM job_events WHERE kind='INVOICED'").fetchone()[0] == 1
        assert client.get(url + "/1").json() == invoice
        assert client.get("/api/v1/invoices", params={"search": "Website"}).json()["total"] == 1
        assert client.get("/api/v1/invoices", params={"search": "missing"}).json()["total"] == 0
        assert client.post(url + "/1/pay", json={"amount": "150"}).json()["amount"] == "150.00"
        # Default pays the remainder, never the full original line again.
        result = client.post(url + "/1/pay", json={})
        assert result.status_code == 200, result.text
        assert result.json()["amount"] == "250.00"
        result = client.post(url + "/1/pay", json={"amount": "800"})
        assert result.status_code == 200, result.text
        assert client.get(url + "/1").json()["status"] == "PAID"
        assert db.execute("SELECT status FROM jobs WHERE id=?", [job_id]).fetchone()[0] == "PAID"
        assert client.post(url + "/1/pay", json={}).json()["already_paid"] is True
        assert client.post(url + "/1/pay", json={"amount": "-50"}).status_code == 200
        updated = client.get(url + "/1").json()
        assert updated["balance"] == "50.00"
        assert updated["status"] == "PARTIAL"
        assert db.execute("SELECT status, paid_date FROM jobs WHERE id=?", [job_id]).fetchone() == ("INVOICED", None)
        assert db.execute("SELECT count(*) FROM job_events WHERE kind IN ('PAYMENT', 'PAID', 'REFUND')").fetchone()[0] == 4
        preview = client.get(url + "/1/preview")
        assert preview.status_code == 200
        assert "Design &amp; development &lt;phase one&gt;" in preview.text
        assert "$1150.00" in preview.text
        pdf = client.get(url + "/1/pdf")
        assert pdf.status_code == 200, pdf.text[:100]
        assert pdf.headers["content-type"] == "application/pdf"
        assert pdf.content.startswith(b"%PDF-")
        assert len(pdf.content) > 1000
        assert (Path(invoice["folder_path"]) / "invoice_1.pdf").read_bytes() == pdf.content
        (tmp_path / "invoice-verification.pdf").write_bytes(pdf.content)
        assert client.get("/api/v1/invoices", params={"status": "PARTIAL"}).json()["total"] == 1
        # The refunded line can be settled again explicitly without amount.
        assert client.post(url + "/1/pay", json={"line": 3}).json()["amount"] == "50.00"
        # A new invoice reopens a previously settled job.
        assert client.post(url, json={"amount": "10"}).json()["seq"] == 2
        assert db.execute("SELECT status, paid_date FROM jobs WHERE id=?", [job_id]).fetchone() == ("INVOICED", None)


@pytest.mark.parametrize("amount", ["garbage", "NaN", "-1", "1.001", "", "1e3", "1,2", "100000000"])
def test_invalid_invoice_money_never_writes(db, amount):
    job_id = add_job("Invoice Client", "Website", "", "1200")[0]
    with TestClient(app) as client:
        response = client.post(f"/api/v1/jobs/{job_id}/invoices", json={"amount": amount})
        assert response.status_code == 422, response.text
    assert db.execute("SELECT count(*) FROM invoices").fetchone()[0] == 0


def test_invalid_payments_and_missing_invoice(db):
    job_id = add_job("Invoice Client", "Website", "", "100")[0]
    url = f"/api/v1/jobs/{job_id}/invoices"
    with TestClient(app) as client:
        assert client.post(url, json={"amount": "100"}).status_code == 201
        for data in [{"line": 2}, {"line": 0}, {"amount": "101"}, {"amount": "-1"}, {"amount": "0"}, {"amount": "oops"}]:
            result = client.post(url + "/1/pay", json=data)
            assert result.status_code == 422, result.text
        for suffix in ["", "/pdf", "/preview"]:
            assert client.get(url + "/99" + suffix).status_code == 404
        assert client.post(url + "/99/pay", json={}).status_code == 404
        assert client.post("/api/v1/jobs/999/invoices", json={"amount": "10"}).status_code == 404
    assert db.execute("SELECT count(*) FROM invoice_payments").fetchone()[0] == 0


def test_legacy_unallocated_refund_reopens_schedule(db):
    from crm_core.services.invoices import create_invoice, record_payment, _derived_status, _line_coverage
    job_id = add_job("Legacy", "Ledger", "", "100")[0]
    create_invoice(job_id, "100", first_due=date.today() - timedelta(days=1))
    record_payment(job_id, 1)
    db.execute("INSERT INTO invoice_payments (id,job_id,seq,line,amount,paid_date) VALUES (nextval('seq_event_id'), ?,1,NULL,-20,CURRENT_DATE)", [job_id])
    assert _derived_status(job_id, 1) == "OVERDUE"
    assert str(_line_coverage(db, job_id, 1)[1]) == "80.00"
    assert record_payment(job_id, 1)["amount"] == "20.00"


def test_invoice_uses_current_client_profile(db):
    job_id = add_job("Original Name", "Website", "", "100")[0]
    url = f"/api/v1/jobs/{job_id}/invoices"
    with TestClient(app) as client:
        assert client.post(url, json={"amount": "100"}).status_code == 201
        db.execute("UPDATE users SET name='Renamed Client' WHERE id=(SELECT user_id FROM jobs WHERE id=?)", [job_id])
        invoice = client.get(url + "/1").json()
        assert invoice["client"] == invoice["user"]["name"] == "Renamed Client"
        assert client.get("/api/v1/invoices", params={"search": "Renamed"}).json()["total"] == 1
        assert "Renamed Client" in client.get(url + "/1/preview").text


def test_concurrent_invoice_writes_do_not_reuse_ids_or_overpay(db):
    from concurrent.futures import ThreadPoolExecutor
    from crm_core.services.invoices import create_invoice, record_payment
    job_id = add_job("Concurrent", "Requests", "", "100")[0]
    with ThreadPoolExecutor(max_workers=2) as pool:
        invoices = list(pool.map(lambda _: create_invoice(job_id, "100"), range(2)))
    assert sorted(invoice["seq"] for invoice in invoices) == [1, 2]

    def pay():
        try:
            return record_payment(job_id, 1, amount="60")
        except ValueError:
            return None

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(lambda _: pay(), range(2)))
    assert sum(result is not None for result in results) == 1
    assert db.execute("SELECT SUM(amount) FROM invoice_payments WHERE job_id=? AND seq=1", [job_id]).fetchone()[0] == 60
