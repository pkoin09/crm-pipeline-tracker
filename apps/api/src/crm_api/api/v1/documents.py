"""Documents API router."""

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse

from crm_api.core.exceptions import NotFoundError
from crm_api.schemas.documents import DocumentGenerate, DocumentResponse
from crm_api.services.documents import DocumentService
from crm_api.services.jobs import JobService as CoreJobService

router = APIRouter(prefix="/documents/jobs/{job_id}", tags=["Documents"])


def get_document_service() -> DocumentService:
    return DocumentService()


def get_job_service() -> CoreJobService:
    return CoreJobService()


@router.post("/proposal", response_model=DocumentResponse)
def generate_proposal(
    job_id: int,
    data: DocumentGenerate,
    doc_service: DocumentService = Depends(get_document_service),
    job_service: CoreJobService = Depends(get_job_service),
):
    """Generate a proposal document for a job."""
    job = job_service.get_job(job_id)
    if not job:
        raise NotFoundError("Job", job_id)

    doc = doc_service.generate_proposal(job_id, data.extra_notes)
    return DocumentResponse.model_validate(doc)


@router.get("/proposal/download")
def download_proposal(
    job_id: int,
    doc_service: DocumentService = Depends(get_document_service),
    job_service: CoreJobService = Depends(get_job_service),
):
    """Download proposal as PDF."""
    job = job_service.get_job(job_id)
    if not job:
        raise NotFoundError("Job", job_id)

    doc = doc_service.get_proposal(job_id)
    if not doc:
        raise NotFoundError("Proposal", job_id)

    with open(doc["path"], "rb") as f:
        pdf_bytes = f.read()

    return StreamingResponse(
        iter([pdf_bytes]),
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{doc['filename']}"'
        },
    )


@router.post("/contract", response_model=DocumentResponse)
def generate_contract(
    job_id: int,
    doc_service: DocumentService = Depends(get_document_service),
    job_service: CoreJobService = Depends(get_job_service),
):
    """Generate a contract document for a job."""
    job = job_service.get_job(job_id)
    if not job:
        raise NotFoundError("Job", job_id)

    doc = doc_service.generate_contract(job_id)
    return DocumentResponse.model_validate(doc)


@router.get("/contract/download")
def download_contract(
    job_id: int,
    doc_service: DocumentService = Depends(get_document_service),
    job_service: CoreJobService = Depends(get_job_service),
):
    """Download contract as PDF."""
    job = job_service.get_job(job_id)
    if not job:
        raise NotFoundError("Job", job_id)

    doc = doc_service.get_contract(job_id)
    if not doc:
        raise NotFoundError("Contract", job_id)

    with open(doc["path"], "rb") as f:
        pdf_bytes = f.read()

    return StreamingResponse(
        iter([pdf_bytes]),
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{doc['filename']}"'
        },
    )