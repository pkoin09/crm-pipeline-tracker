"""Invoices API router."""

from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.responses import StreamingResponse
from duckdb import DuckDBPyConnection
from typing import Optional
from datetime import date

from crm_api.core.database import get_db
from crm_api.core.exceptions import NotFoundError
from crm_api.schemas.invoices import (
    InvoiceCreate,
    InvoiceResponse,
    InvoiceListParams,
    InvoiceListResponse,
    PaymentCreate,
    PaymentResponse,
)
from crm_api.services.invoices import InvoiceService
from crm_api.services.events import EventService
from crm_api.services.jobs import JobService

router = APIRouter(prefix="/jobs/{job_id}/invoices", tags=["Invoices"])


def get_invoice_service() -> InvoiceService:
    return InvoiceService()


def get_event_service() -> EventService:
    return EventService()


def get_job_service() -> JobService:
    return JobService()


# Global invoices list endpoint
global_invoices_router = APIRouter(prefix="/invoices", tags=["Invoices"])


@global_invoices_router.get("", response_model=InvoiceListResponse)
def list_invoices(
    params: InvoiceListParams = Depends(),
    service: InvoiceService = Depends(get_invoice_service),
):
    """List all invoices with filtering and pagination."""
    invoices, total = service.list_invoices(
        page=params.page,
        page_size=params.page_size,
        status=params.status,
    )
    return InvoiceListResponse.create(
        items=[InvoiceResponse.model_validate(i) for i in invoices],
        total=total,
        page=params.page,
        page_size=params.page_size,
    )


@router.post("", response_model=InvoiceResponse, status_code=201)
def create_invoice(
    job_id: int,
    invoice: InvoiceCreate,
    invoice_service: InvoiceService = Depends(get_invoice_service),
    job_service: JobService = Depends(get_job_service),
    event_service: EventService = Depends(get_event_service),
):
    """Create a new invoice for a job."""
    # Verify job exists
    job = job_service.get_job(job_id)
    if not job:
        raise NotFoundError("Job", job_id)

    created = invoice_service.create_invoice(
        job_id=job_id,
        amount=invoice.amount,
        installments=invoice.installments,
        every=invoice.every,
        first_due=invoice.first_due,
        anchor_day=invoice.anchor_day,
        memo=invoice.memo,
    )
    event_service.log_event(
        job_id=job_id,
        kind="invoice_created",
        notes=f"Created invoice #{created.seq} for ${created.total}",
    )
    return InvoiceResponse.model_validate(created)


@router.get("/{seq}", response_model=InvoiceResponse)
def get_invoice(
    job_id: int,
    seq: int,
    invoice_service: InvoiceService = Depends(get_invoice_service),
):
    """Get a single invoice by job ID and sequence number."""
    invoice = invoice_service.get_invoice(job_id, seq)
    if not invoice:
        raise NotFoundError("Invoice", f"{job_id}/{seq}")
    return InvoiceResponse.model_validate(invoice)


@router.post("/{seq}/pay", response_model=PaymentResponse)
def record_payment(
    job_id: int,
    seq: int,
    payment: PaymentCreate,
    invoice_service: InvoiceService = Depends(get_invoice_service),
    event_service: EventService = Depends(get_event_service),
):
    """Record a payment for an invoice."""
    invoice = invoice_service.get_invoice(job_id, seq)
    if not invoice:
        raise NotFoundError("Invoice", f"{job_id}/{seq}")

    result = invoice_service.record_payment(
        job_id=job_id,
        seq=seq,
        line=payment.line,
        amount=payment.amount,
        paid_date=payment.paid_date,
        notes=payment.notes,
    )

    event_service.log_event(
        job_id=job_id,
        kind="payment_received",
        notes=f"Payment of ${result['amount']} recorded for invoice #{seq}",
    )
    return PaymentResponse(**result)


@router.get("/{seq}/pdf")
def download_invoice_pdf(
    job_id: int,
    seq: int,
    invoice_service: InvoiceService = Depends(get_invoice_service),
    job_service: JobService = Depends(get_job_service),
):
    """Download invoice as PDF."""
    invoice = invoice_service.get_invoice(job_id, seq)
    if not invoice:
        raise NotFoundError("Invoice", f"{job_id}/{seq}")

    job = job_service.get_job(job_id)
    if not job:
        raise NotFoundError("Job", job_id)

    pdf_bytes = render_invoice_pdf(invoice, job)

    return StreamingResponse(
        iter([pdf_bytes]),
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="invoice-{job_id}-{seq}.pdf"'
        },
    )


@router.get("/{seq}/preview")
def preview_invoice_html(
    job_id: int,
    seq: int,
    invoice_service: InvoiceService = Depends(get_invoice_service),
    job_service: JobService = Depends(get_job_service),
):
    """Preview invoice as HTML."""
    from crm_core.pdf.invoices import render_invoice_html

    invoice = invoice_service.get_invoice(job_id, seq)
    if not invoice:
        raise NotFoundError("Invoice", f"{job_id}/{seq}")

    job = job_service.get_job(job_id)
    if not job:
        raise NotFoundError("Job", job_id)

    html = render_invoice_html(invoice, job)
    return Response(content=html, media_type="text/html")