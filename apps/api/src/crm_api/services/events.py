"""Events service wrapper for API."""

from typing import List, Optional, Dict, Any

from crm_core.services.events import list_events as core_list_events, log_event as core_log_event


class EventService:
    def list_events(
        self,
        job_id: int,
        page: int = 1,
        page_size: int = 20,
        kind: Optional[str] = None,
    ) -> tuple[List[Dict[str, Any]], int]:
        events = core_list_events(job_id)
        if kind:
            events = [e for e in events if e.get("kind") == kind]
        total = len(events)
        start = (page - 1) * page_size
        end = start + page_size
        return events[start:end], total

    def log_event(self, job_id: int, kind: str, notes: Optional[str] = None, doc_path: Optional[str] = None) -> None:
        core_log_event(job_id=job_id, kind=kind, notes=notes, doc_path=doc_path)