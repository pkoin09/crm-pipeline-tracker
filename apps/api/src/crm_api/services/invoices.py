"""Adapt the shared invoice ledger and renderer to the HTTP contract."""
from crm_core.services import invoices as core
from crm_core.services.jobs import get_job
from crm_api.core.exceptions import ValidationError


class InvoiceService:
    @staticmethod
    def _response(payload):
        if payload is None:
            return None
        return {**payload, "payments": [dict(zip(("id", "line", "amount", "paid_date", "notes"),
                                                (p[0], p[1], str(p[2]), p[3], p[4])))
                                        for p in payload["payments"]]}

    def create_invoice(self, **kwargs):
        try:
            return self._response(core.create_invoice(**kwargs))
        except ValueError as exc:
            raise ValidationError(str(exc)) from exc

    def get_invoice(self, job_id, seq):
        return self._response(core.invoice_render_payload(job_id, seq))

    def list_invoices(self, page=1, page_size=20, status=None, search=None):
        rows = core.list_invoices(status)
        if search:
            term = search.casefold().strip()
            rows = [row for row in rows if term in f"{row.invoice_number} {row.job_id}-{row.seq} {row.client} {row.memo or ''} {get_job(row.job_id).title}".casefold()]
        total = len(rows)
        rows = rows[(page - 1) * page_size:page * page_size]
        return [self.get_invoice(row.job_id, row.seq) for row in rows], total

    def record_payment(self, **kwargs):
        try:
            return core.record_payment(**kwargs)
        except ValueError as exc:
            raise ValidationError(str(exc)) from exc

    def render_html(self, invoice, job=None):
        # The PDF/CLI contract uses ledger tuples; the HTTP contract uses objects.
        payload = {**invoice, "payments": [tuple(p[key] for key in ("id", "line", "amount", "paid_date", "notes")) for p in invoice["payments"]]}
        return core.InvoiceService().render_html(payload)

    def render_pdf(self, invoice, job=None):
        from weasyprint import HTML
        from pathlib import Path
        import os
        import tempfile
        pdf = HTML(string=self.render_html(invoice)).write_pdf()
        folder = Path(invoice["folder_path"])
        folder.mkdir(parents=True, exist_ok=True)
        # An interrupted download must not truncate the last valid local PDF.
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(dir=folder, suffix=".pdf", delete=False) as stream:
                temporary = Path(stream.name)
                stream.write(pdf)
            os.replace(temporary, folder / f"invoice_{invoice['seq']}.pdf")
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)
        return pdf
