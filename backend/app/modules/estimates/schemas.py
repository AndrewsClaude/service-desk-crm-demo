from datetime import datetime
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

from app.db.enums import EstimateStatus
from app.modules.inventory.schemas import UserRef

Comment = Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)]
RequiredComment = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)
]


class EstimateCreate(BaseModel):
    comment: Comment | None = None


class EstimateDecision(BaseModel):
    comment: Comment | None = None


class EstimateReject(BaseModel):
    comment: RequiredComment


class EstimateOut(BaseModel):
    id: int
    status: EstimateStatus
    works_total: Decimal
    parts_total: Decimal
    total: Decimal
    comment: str | None
    proposed_by: UserRef
    decided_by: UserRef | None = None
    decided_at: datetime | None = None
    decision_comment: str | None = None
    created_at: datetime


class EstimateListResponse(BaseModel):
    items: list[EstimateOut]
    total: int
