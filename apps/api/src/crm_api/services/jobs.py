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
from crm_core.services.jobs import JobService as CoreJobService


class JobService:
    def __init__(self):
        self.core = CoreJobService()

    def get_job(self, job_id: int) -> Optional[Job]:
        return self.core.get_job(job_id)

    def create_job(
        self,
        client: str,
        title: str,
        url: str = "",
        pay: str = "",
        city: str = None,
    ) -> Job:
        return self.core.create_job(client=client, title=title, url=url, pay=pay, city=city)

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
        total = len(jobs)
        start = (page - 1) * page_size
        end = start + page_size
        return jobs[start:end], total

    def update_job(self, job_id: int, **kwargs) -> Optional[Job]:
        return self.core.get_job(job_id)

    def transition_job(self, job_id: int, new_status: str) -> Optional[Job]:
        self.core.transition_job(job_id, new_status)
        return self.core.get_job(job_id)

    def soft_delete_job(self, job_id: int) -> bool:
        self.core.soft_delete_job(job_id)
        return True

    def get_pipeline_counts(self) -> Dict[str, int]:
        return self.core.get_pipeline_counts()