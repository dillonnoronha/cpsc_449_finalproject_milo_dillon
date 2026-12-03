"""Task reminder emails using the Resend API (https://resend.com).

This is our private (API key) third-party integration. The key stays on the
server in RESEND_API_KEY; the browser never sees it.
"""
import os
from typing import Annotated

import httpx
from fastapi import APIRouter, HTTPException, Path
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from .auth import CurrentUser
from .database import DbSession, database_error
from .models import Task

RESEND_URL = "https://api.resend.com/emails"

router = APIRouter(tags=["reminders"])


def build_reminder_text(task: Task) -> str:
    """Write the plain-text body of the reminder email for one task."""
    due = task.due_date.strftime("%B %d, %Y at %I:%M %p UTC") if task.due_date else "no due date"
    lines = [
        f"Reminder: {task.title}",
        f"Status: {task.status}",
        f"Due: {due}",
    ]
    if task.description:
        lines.append(f"Details: {task.description}")
    return "\n".join(lines)


def send_email(to_address: str, subject: str, text: str) -> None:
    """Send one email through Resend, or raise an HTTP error the frontend can show."""
    api_key = os.environ.get("RESEND_API_KEY", "")
    if not api_key:
        raise HTTPException(status_code=503, detail="Email reminders are not set up on the server.")

    # onboarding@resend.dev is Resend's test sender; set RESEND_FROM once you verify a domain.
    sender = os.environ.get("RESEND_FROM", "Task Manager <onboarding@resend.dev>")
    try:
        response = httpx.post(
            RESEND_URL,
            headers={"Authorization": f"Bearer {api_key}"},
            json={"from": sender, "to": [to_address], "subject": subject, "text": text},
            timeout=10,
        )
    except httpx.HTTPError:
        raise HTTPException(status_code=502, detail="Could not reach the email service.") from None
    if response.status_code >= 400:
        raise HTTPException(status_code=502, detail="The email service rejected the reminder.")


@router.post("/tasks/{task_id}/reminder")
def send_task_reminder(task_id: Annotated[int, Path(ge=1, le=2**31 - 1)], db: DbSession, user: CurrentUser):
    """POST /tasks/{id}/reminder — email the signed-in owner a reminder about their task."""
    try:
        task = db.scalar(select(Task).where(Task.id == task_id, Task.user_id == user.id))
    except SQLAlchemyError:
        raise database_error() from None
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found.")

    # Resend's free test mode only delivers to your own inbox, so for demos you can
    # send every reminder to one address by setting RESEND_TEST_RECIPIENT.
    to_address = os.environ.get("RESEND_TEST_RECIPIENT") or user.email
    send_email(to_address, f"Task reminder: {task.title}", build_reminder_text(task))
    return {"message": f"Reminder sent to {to_address}."}
