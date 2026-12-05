"""Admin-only routes (the RBAC part of the project).

`AdminUser` (from auth.py) checks the signed-in user's role in the database
on every request, so a regular user gets 403 even if they call the URL directly.
"""
from fastapi import APIRouter
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from .auth import AdminUser
from .database import DbSession, database_error
from .models import User
from .schemas import UserSummary

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get("/users", response_model=list[UserSummary])
def list_users(db: DbSession, admin: AdminUser):
    """GET /admin/users — list every user's id, name, email, and role (admins only)."""
    try:
        rows = db.execute(select(User.id, User.name, User.email, User.role).order_by(User.id))
        return rows.mappings().all()
    except SQLAlchemyError:
        raise database_error() from None
