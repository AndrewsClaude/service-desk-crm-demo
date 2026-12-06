from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.modules.auth.schemas import UserOut


class AuditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    actor: UserOut | None
    action: str
    entity_type: str
    entity_id: int | None
    summary: str
    payload: dict | None
    created_at: datetime
