from datetime import datetime

from pydantic import BaseModel


class AttachmentOut(BaseModel):
    id: int
    original_name: str
    content_type: str
    size_bytes: int
    uploaded_by: int
    created_at: datetime


class AttachmentListResponse(BaseModel):
    items: list[AttachmentOut]
