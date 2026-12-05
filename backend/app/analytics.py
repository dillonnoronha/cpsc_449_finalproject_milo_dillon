"""GET /analytics: simple task statistics for the signed-in user's dashboard."""
from datetime import datetime, timezone

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError

from .auth import CurrentUser
from .database import DbSession, database_error
from .models import Task

router = APIRouter(tags=["analytics"])


class TaskAnalytics(BaseModel):
    """Counts of the user's tasks and how much is done."""

    total_tasks: int
    todo: int
    in_progress: int
    completed: int
    overdue: int
    completion_rate: float


@router.get("/analytics", response_model=TaskAnalytics)
def task_analytics(db: DbSession, user: CurrentUser):
    """Count the signed-in user's tasks by status, plus how many are overdue."""
    try:
        # One row per status, e.g. [("todo", 3), ("completed", 2)].
        rows = db.execute(
            select(Task.status, func.count()).where(Task.user_id == user.id).group_by(Task.status)
        ).all()
        # Overdue = has a due date in the past and isn't completed yet.
        overdue = db.scalar(
            select(func.count()).where(
                Task.user_id == user.id,
                Task.status != "completed",
                Task.due_date < datetime.now(timezone.utc),
            )
        )
    except SQLAlchemyError:
        raise database_error() from None

    counts = dict(rows)
    total = sum(counts.values())
    completed = counts.get("completed", 0)
    return TaskAnalytics(
        total_tasks=total,
        todo=counts.get("todo", 0),
        in_progress=counts.get("in_progress", 0),
        completed=completed,
        overdue=overdue,
        completion_rate=round(completed / total * 100, 1) if total else 0.0,
    )
