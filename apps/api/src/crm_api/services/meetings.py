"""Meeting service wrapper for API."""

from typing import List, Optional, Dict, Any
from datetime import date, time

from crm_core.services.meetings import (
    list_meetings as core_list_meetings,
    add_meeting as core_add_meeting,
)
from crm_core.services.meetings import MeetingService as CoreMeetingService


class MeetingService:
    def __init__(self):
        self.core = CoreMeetingService()

    def list_meetings(
        self,
        page: int = 1,
        page_size: int = 20,
        job_id: Optional[int] = None,
    ) -> tuple[List[Dict[str, Any]], int]:
        meetings = core_list_meetings(job_id=job_id)
        total = len(meetings)
        start = (page - 1) * page_size
        end = start + page_size
        return meetings[start:end], total

    def create_meeting(
        self,
        job_id: int,
        meeting_date: date,
        meeting_time: time,
        title: str,
        notes: Optional[str] = None,
        description: Optional[str] = None,
    ) -> Dict[str, Any]:
        return core_add_meeting(
            job_id=job_id,
            meeting_date=meeting_date,
            meeting_time=meeting_time,
            title=title,
            notes=notes,
            description=description,
        )

    def get_meeting(self, meeting_id: int) -> Optional[Dict[str, Any]]:
        return self.core.get_meeting(meeting_id)

    def update_meeting(self, meeting_id: int, **kwargs) -> Optional[Dict[str, Any]]:
        return self.core.update_meeting(meeting_id, **kwargs)

    def delete_meeting(self, meeting_id: int) -> bool:
        self.core.delete_meeting(meeting_id)
        return True