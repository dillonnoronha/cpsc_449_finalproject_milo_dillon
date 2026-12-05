"""Task reminder emails using the Resend API (https://resend.com).

This is our private (API key) third-party integration. The key stays on the
server in RESEND_API_KEY; the browser never sees it.
"""
import os
from typing import Annotated

import httpx
from fastapi import APIRouter, HTTPException, Path
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from .auth import CurrentUser
from .database import DbSession, database_error
from .models import Task

RESEND_URL = "https://api.resend.com/emails"

router = APIRouter(tags=["reminders"])


class ReminderResponse(BaseModel):
    """What the frontend gets back after Resend accepts the email."""

    task_id: int
    message_id: str


def build_reminder_text(task: Task) -> str:
    """Write the plain-text body of the reminder email for one task."""
    due = task.due_date.strftime("%B %d, %Y at %I:%M %p UTC")
    lines = [f"Reminder: {task.title}", f"Status: {task.status}", f"Due: {due}"]
    if task.description:
        lines.append(f"Details: {task.description}")
    return "\n".join(lines)


def send_email(to_address: str, subject: str, text: str) -> str:
    """Send one email through Resend and return Resend's message id.

    Raises an HTTP error the frontend can show if the key is missing or Resend fails.
    """
    api_key = os.environ.get("RESEND_API_KEY", "")
    if not api_key:
        raise HTTPException(status_code=503, detail="Email reminders are not set up on the server.")

    # onboarding@resend.dev is Resend's shared test sender.
    sender = os.environ.get("RESEND_FROM_EMAIL") or "onboarding@resend.dev"
    try:
        response = httpx.post(
            RESEND_URL,
            headers={"Authorization": f"Bearer {api_key}"},
            json={"from": f"Taskly <{sender}>", "to": [to_address], "subject": subject, "text": text},
            timeout=10,
        )
    except httpx.HTTPError:
        raise HTTPException(status_code=502, detail="Could not reach the email service.") from None
    if response.status_code >= 400:
        # Pass along Resend's reason (for example "you can only send testing emails to your own address").
        reason = response.json().get("message", "") if "json" in response.headers.get("content-type", "") else ""
        raise HTTPException(status_code=502, detail=f"The email service rejected the reminder. {reason}".strip())
    return response.json().get("id", "")


@router.post("/tasks/{task_id}/reminder", response_model=ReminderResponse)
def send_task_reminder(task_id: Annotated[int, Path(ge=1, le=2**31 - 1)], db: DbSession, user: CurrentUser):
    """POST /tasks/{id}/reminder: email the signed-in owner a reminder about their task.

    404 if the task isn't theirs, 422 if it has no due date, 200 with the Resend message id.
    """
    try:
        task = db.scalar(select(Task).where(Task.id == task_id, Task.user_id == user.id))
    except SQLAlchemyError:
        raise database_error() from None
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found.")
    if task.due_date is None:
        raise HTTPException(status_code=422, detail="Add a due date before sending a reminder.")

    # Resend's test mode only delivers to approved inboxes, so for demos every
    # reminder can go to one address set in RESEND_TEST_RECIPIENT.
    to_address = os.environ.get("RESEND_TEST_RECIPIENT") or user.email
    message_id = send_email(to_address, f"Taskly reminder: {task.title}", build_reminder_text(task))
    return ReminderResponse(task_id=task.id, message_id=message_id)
