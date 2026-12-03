"""POST /auth/register: let a new person create an account.

New accounts always get the "user" role. Admins can't be created from the
public sign-up form.
"""
from typing import Annotated

from fastapi import APIRouter, HTTPException, status
from pydantic import BaseModel, Field, SecretStr, StringConstraints
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from .database import DbSession, database_error
from .models import User
from .schemas import UserSummary
from .security import hash_password

router = APIRouter(prefix="/auth", tags=["authentication"])


class RegisterRequest(BaseModel):
    """What the sign-up form sends: name, email, and a password of 8+ characters."""

    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]
    email: Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=3, max_length=320, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$"),
    ]
    password: Annotated[SecretStr, Field(min_length=8, max_length=1024)]


def email_taken(db: DbSession, email: str) -> bool:
    """Check if an account already uses this email (ignoring upper/lower case)."""
    return db.scalar(select(User.id).where(func.lower(User.email) == email.lower())) is not None


@router.post("/register", response_model=UserSummary, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: DbSession):
    """Create a new regular user. 201 on success, 409 if the email is already used."""
    try:
        if email_taken(db, payload.email):
            raise HTTPException(status_code=409, detail="An account with that email already exists.")
        user = User(
            name=payload.name,
            email=payload.email,
            role="user",
            password_hash=hash_password(payload.password.get_secret_value()),
        )
        db.add(user)
        db.commit()
    except IntegrityError:
        # Two sign-ups with the same email at the same moment: the database's unique rule catches it.
        db.rollback()
        raise HTTPException(status_code=409, detail="An account with that email already exists.") from None
    except SQLAlchemyError:
        db.rollback()
        raise database_error() from None
    return user
