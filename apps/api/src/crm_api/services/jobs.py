"""Job service wrapper for API."""

from typing import List, Optional, Dict, Any
from datetime import date

from crm_core.services.jobs import (
    get_job as core_get_job,
    add_job as core_add_job,
    list_jobs as core_list_jobs,
    update_job_status as core_update_job_status,
)
from crm_core.models import Job
from crm_api.services.users import client_errors
from crm_core.services.jobs import JobService as CoreJobService


class JobService:
    def __init__(self):
        self.core = CoreJobService()

    def get_job(self, job_id: int) -> Optional[Job]:
        return self.core.get_job(job_id)

    @client_errors
    def create_job(
        self,
        client: str,
        title: str,
        url: str = "",
        pay: str = "",
        city: str = None,
        user_id: int | None = None,
    ) -> Job:
        return self.core.create_job(client=client, title=title, url=url, pay=pay, city=city, user_id=user_id)

    def list_jobs(
        self,
        page: int = 1,
        page_size: int = 20,
        status: Optional[str] = None,
        search: Optional[str] = None,
        sort_by: Optional[str] = None,
        sort_desc: bool = False,
    ) -> tuple[List[Job], int]:
        jobs = self.core.list_jobs(status=status, desc=sort_desc)
        if search:
            query = search.casefold()
            jobs = [job for job in jobs if query in job.client.casefold() or query in job.title.casefold()]
        if sort_by in {"id", "client", "title", "status", "applied_date"}:
            jobs.sort(key=lambda job: getattr(job, sort_by), reverse=sort_desc)
        total = len(jobs)
        start = (page - 1) * page_size
        end = start + page_size
        return jobs[start:end], total

    @client_errors
    def update_job(self, job_id: int, **kwargs) -> Optional[Job]:
        return self.core.update_job(job_id, **kwargs)

    def validate_financial_status(self, job_id: int, new_status: str) -> None:
        from crm_api.core.exceptions import ValidationError
        from crm_core.services.invoices import job_is_fully_paid
        from crm_core.db import get_db
        if new_status == "PAID" and not job_is_fully_paid(job_id):
            raise ValidationError("Record invoice payments before marking this job paid")
        if new_status == "INVOICED":
            conn = get_db()
            try:
                exists = conn.execute("SELECT 1 FROM invoices WHERE job_id=? LIMIT 1", [job_id]).fetchone()
            finally:
                conn.close()
            if not exists:
                raise ValidationError("Create an invoice before marking this job invoiced")

    def transition_job(self, job_id: int, new_status: str) -> Optional[Job]:
        self.validate_financial_status(job_id, new_status)
        self.core.transition_job(job_id, new_status)
        return self.core.get_job(job_id)

    def soft_delete_job(self, job_id: int) -> bool:
        self.core.soft_delete_job(job_id)
        return True

    def get_pipeline_counts(self) -> Dict[str, int]:
        return self.core.get_pipeline_counts()