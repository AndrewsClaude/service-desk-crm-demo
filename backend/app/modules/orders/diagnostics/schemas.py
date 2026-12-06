from datetime import datetime
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

Description = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=5000)
]
OptionalText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=5000)]


class DiagnosticCreate(BaseModel):
    description: Description
    findings: OptionalText = ""
    proposed_works: OptionalText = ""
    needed_parts: OptionalText = ""
    estimated_cost: Decimal | None = Field(default=None, ge=0)


class AuthorRef(BaseModel):
    id: int
    full_name: str


class DiagnosticOut(BaseModel):
    id: int
    order_id: int
    author: AuthorRef
    description: str
    findings: str
    proposed_works: str
    needed_parts: str
    estimated_cost: Decimal | None
    created_at: datetime


class DiagnosticListResponse(BaseModel):
    items: list[DiagnosticOut]
