"""Document schemas for the API."""

from typing import Optional
from pydantic import BaseModel, Field, ConfigDict


class DocumentGenerate(BaseModel):
    extra_notes: Optional[str] = None


class DocumentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    job_id: int
    path: str
    filename: str