"""Invoice service wrapper for API."""

from typing import List, Optional, Dict, Any
from datetime import date

from crm_core.services.invoices import (
    create_invoice as core_create_invoice,
    invoice_render_payload as core_get_invoice,
    list_invoices as core_list_invoices,
    record_payment as core_record_payment,
)
from crm_core.pdf.invoices import (
    build_invoice_pdf as core_render_invoice_pdf,
    invoice_html as core_render_invoice_html,
)


class InvoiceService:
    def create_invoice(
        self,
        job_id: int,
        amount: str,
        installments: int = 1,
        every: str = "month",
        first_due: Optional[date] = None,
        anchor_day: Optional[int] = None,
        memo: Optional[str] = None,
    ) -> Dict[str, Any]:
        return core_create_invoice(
            job_id=job_id,
            amount=amount,
            installments=installments,
            every=every,
            first_due=first_due,
            anchor_day=anchor_day,
            memo=memo,
        )

    def get_invoice(self, job_id: int, seq: int) -> Optional[Dict[str, Any]]:
        return core_get_invoice(job_id, seq)

    def list_invoices(
        self,
        page: int = 1,
        page_size: int = 20,
        status: Optional[str] = None,
    ) -> tuple[List[Dict[str, Any]], int]:
        invoices = core_list_invoices()
        if status:
            invoices = [i for i in invoices if i.get("status") == status]
        total = len(invoices)
        start = (page - 1) * page_size
        end = start + page_size
        return invoices[start:end], total

    def record_payment(
        self,
        job_id: int,
        seq: int,
        line: Optional[int] = None,
        amount: Optional[str] = None,
        paid_date: Optional[date] = None,
        notes: Optional[str] = None,
    ) -> Dict[str, Any]:
        return core_record_payment(
            job_id=job_id,
            seq=seq,
            line=line,
            amount=amount,
            paid_date=paid_date,
            notes=notes,
        )

    def render_pdf(self, invoice: Dict[str, Any], job: Dict[str, Any]) -> bytes:
        return core_render_invoice_pdf(invoice, job)

    def render_html(self, invoice: Dict[str, Any], job: Dict[str, Any]) -> str:
        return core_render_invoice_html(invoice, job)