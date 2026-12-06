from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.db.enums import Role
from app.modules.auth.schemas import UserOut, Username

FullName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Email = Annotated[str, StringConstraints(strip_whitespace=True, max_length=255)]
Specialization = Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)]


class UserCreate(BaseModel):
    full_name: FullName
    username: Username
    email: Email | None = None
    password: str = Field(min_length=8, max_length=200)
    role: Role
    specialization: Specialization | None = None


class UserUpdate(BaseModel):
    full_name: FullName | None = None
    email: Email | None = None
    specialization: Specialization | None = None
    is_active: bool | None = None
    role: Role | None = None


class ResetPasswordRequest(BaseModel):
    new_password: str = Field(min_length=8, max_length=200)


class UserListResponse(BaseModel):
    items: list[UserOut]
    total: int
    page: int
    page_size: int


class UserOptionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    role: Role


class UserOptionListResponse(BaseModel):
    items: list[UserOptionOut]
    total: int
    page: int
    page_size: int
