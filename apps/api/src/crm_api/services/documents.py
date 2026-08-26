"""Document service wrapper for API."""

from typing import Optional, Dict, Any

from crm_core.services.documents import (
    generate_proposal as core_generate_proposal,
    get_proposal as core_get_proposal,
    generate_contract as core_generate_contract,
    get_contract as core_get_contract,
)


class DocumentService:
    def generate_proposal(self, job_id: int, extra_notes: Optional[str] = None) -> Dict[str, Any]:
        return core_generate_proposal(job_id, extra_notes)

    def get_proposal(self, job_id: int) -> Optional[Dict[str, Any]]:
        return core_get_proposal(job_id)

    def generate_contract(self, job_id: int) -> Dict[str, Any]:
        return core_generate_contract(job_id)

    def get_contract(self, job_id: int) -> Optional[Dict[str, Any]]:
        return core_get_contract(job_id)