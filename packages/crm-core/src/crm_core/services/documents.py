"""Document business logic (proposals, contracts)."""

import json
import logging
from typing import Optional, Dict, Any
from pathlib import Path

from crm_core.services.jobs import get_job, update_job_status
from crm_core.models import JobStatus
from crm_core.services.events import log_event

log = logging.getLogger(__name__)


def _record_document(job, milestone: str, path: str) -> None:
    """Record regenerated documents without moving later work backwards."""
    earlier = {"APPLIED"} if milestone == "PROPOSED" else {"APPLIED", "PROPOSED"}
    if job.status in earlier:
        update_job_status(job.id, milestone, doc_path=path)
    else:
        log_event(job.id, milestone, doc_path=path, notes="Document generated; job status unchanged")


def generate_proposal(job_id: int, extra_notes: Optional[str] = None) -> Dict[str, Any]:
    """Generate a proposal PDF for a job."""
    job = get_job(job_id)
    if job is None:
        raise ValueError(f"Job #{job_id} not found")

    # Load proposal_notes from info.json if available
    if extra_notes is None:
        notes_path = Path(job.folder_path) / "info.json"
        try:
            data = json.loads(notes_path.read_text())
            extra_notes = data.get("proposal_notes", "")
        except FileNotFoundError:
            extra_notes = ""
        except Exception:
            extra_notes = ""

    from crm_core.pdf.proposals import build_proposal_pdf

    out = build_proposal_pdf(
        job.id,
        job.client,
        job.title,
        job.pay,
        job.url,
        job.folder_path,
        extra_notes=extra_notes,
    )
    _record_document(job, JobStatus.PROPOSED.value, out)
    return {"job_id": job.id, "path": out, "filename": Path(out).name}


def get_proposal(job_id: int) -> Optional[Dict[str, Any]]:
    """Get proposal path for a job."""
    job = get_job(job_id)
    if job is None:
        return None
    proposal_path = Path(job.folder_path) / "proposal.pdf"
    if proposal_path.exists():
        return {"job_id": job.id, "path": str(proposal_path), "filename": "proposal.pdf"}
    return None


def generate_contract(job_id: int) -> Dict[str, Any]:
    """Generate a contract PDF for a job."""
    job = get_job(job_id)
    if job is None:
        raise ValueError(f"Job #{job_id} not found")

    from crm_core.pdf.contracts import build_contract_pdf

    out = build_contract_pdf(
        job.id,
        job.client,
        job.title,
        job.pay,
        job.url,
        job.folder_path,
    )
    _record_document(job, JobStatus.ACCEPTED.value, out)
    return {"job_id": job.id, "path": out, "filename": Path(out).name}


def get_contract(job_id: int) -> Optional[Dict[str, Any]]:
    """Get contract path for a job."""
    job = get_job(job_id)
    if job is None:
        return None
    contract_path = Path(job.folder_path) / "contract.pdf"
    if contract_path.exists():
        return {"job_id": job.id, "path": str(contract_path), "filename": "contract.pdf"}
    return None


class DocumentService:
    """Service class for document operations."""

    def generate_proposal(self, job_id: int, extra_notes: Optional[str] = None) -> Dict[str, Any]:
        return generate_proposal(job_id, extra_notes)

    def get_proposal(self, job_id: int) -> Optional[Dict[str, Any]]:
        return get_proposal(job_id)

    def generate_contract(self, job_id: int) -> Dict[str, Any]:
        return generate_contract(job_id)

    def get_contract(self, job_id: int) -> Optional[Dict[str, Any]]:
        return get_contract(job_id)