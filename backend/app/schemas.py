from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, SecretStr, StringConstraints

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]
Status = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=50)]


# The body of POST /auth/login: email and password.
class LoginRequest(BaseModel):
    email: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=320)]
    password: Annotated[SecretStr, Field(min_length=1, max_length=1024)]


# What login returns: the JWT access token and how many seconds it lasts.
class TokenResponse(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"
    expires_in: int


# Public info about a user (never includes the password hash).
class UserSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    email: str
    role: str


# The fields a client may send when creating or updating a task.
class TaskCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: Title
    description: str | None = None
    status: Status = "todo"
    due_date: datetime | None = None


# How a task is sent back to the client.
class TaskResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str | None
    status: str
    created_at: datetime
    user_id: int | None = None
    due_date: datetime | None = None
    google_event_id: str | None = None
