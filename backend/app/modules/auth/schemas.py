from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.db.enums import Role

Username = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)]


class LoginRequest(BaseModel):
    username: Username
    password: str = Field(min_length=1, max_length=200)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    username: str
    email: str | None
    role: Role
    specialization: str | None
    is_active: bool


class LoginResponse(BaseModel):
    user: UserOut


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=200)
    new_password: str = Field(min_length=8, max_length=200)


class MessageResponse(BaseModel):
    message: str
