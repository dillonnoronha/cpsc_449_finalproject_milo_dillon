"""Google Calendar integration (OAuth 2.0): add a task's due date to the user's calendar.

How it works:
1. The dashboard calls GET /auth/google/start and sends the browser to Google's sign-in page.
2. Google sends the browser back to GET /auth/google/callback with a one-time code.
3. The backend swaps that code for tokens and saves them in the google_tokens table.
4. POST /tasks/{id}/calendar uses the saved token to create a calendar event.

The client secret and Google tokens never leave the backend.
"""
import hashlib
import hmac
import os
import time
from datetime import datetime, timedelta, timezone
from typing import Annotated
from urllib.parse import urlencode

import httpx
from fastapi import APIRouter, HTTPException, Path, Query
from fastapi.responses import RedirectResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from .auth import CurrentUser, get_signing_key
from .config import frontend_origins
from .database import DbSession, database_error
from .models import GoogleToken, Task

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
EVENTS_URL = "https://www.googleapis.com/calendar/v3/calendars/primary/events"
DEFAULT_SCOPE = "https://www.googleapis.com/auth/calendar.events.owned"
STATE_TTL_SECONDS = 600

router = APIRouter(tags=["google calendar"])


class GoogleStatus(BaseModel):
    """Whether Google Calendar is set up on the server and connected for this user."""

    configured: bool
    connected: bool


class CalendarEvent(BaseModel):
    """What the frontend gets back after the event is created."""

    task_id: int
    event_id: str
    html_link: str | None = None


def google_settings() -> dict[str, str]:
    """Read the Google OAuth settings from the environment, or 503 if they're missing."""
    settings = {
        "client_id": os.environ.get("GOOGLE_CLIENT_ID", ""),
        "client_secret": os.environ.get("GOOGLE_CLIENT_SECRET", ""),
        "redirect_uri": os.environ.get("GOOGLE_REDIRECT_URI", ""),
        "scope": os.environ.get("GOOGLE_CALENDAR_SCOPE", DEFAULT_SCOPE),
    }
    if not (settings["client_id"] and settings["client_secret"] and settings["redirect_uri"]):
        raise HTTPException(status_code=503, detail="Google Calendar is not set up on the server.")
    return settings


def make_state(user_id: int) -> str:
    """Make a signed, short-lived 'state' value that says which user started the sign-in.

    Google hands it back to the callback unchanged, so we can trust who it was for
    and reject fake or old callbacks.
    """
    expires = int(time.time()) + STATE_TTL_SECONDS
    message = f"{user_id}.{expires}"
    signature = hmac.new(get_signing_key(), b"google-state:" + message.encode(), hashlib.sha256).hexdigest()
    return f"{message}.{signature}"


def read_state(state: str) -> int:
    """Check the state's signature and expiry, and return the user id inside it."""
    try:
        user_id, expires, signature = state.split(".")
        message = f"{user_id}.{expires}"
        expected = hmac.new(get_signing_key(), b"google-state:" + message.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(signature, expected) or int(expires) < time.time():
            raise ValueError
        return int(user_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid or expired Google sign-in. Please try again.") from None


def frontend_url(result: str) -> str:
    """Where to send the browser after Google sign-in, e.g. http://localhost:5173/?google=connected."""
    origins = frontend_origins()
    base = origins[0] if origins else ""
    return f"{base}/?google={result}"


def call_google_token_endpoint(data: dict[str, str]) -> dict:
    """POST to Google's token endpoint (used for both the first code swap and refreshes)."""
    try:
        response = httpx.post(TOKEN_URL, data=data, timeout=10)
    except httpx.HTTPError:
        raise HTTPException(status_code=502, detail="Could not reach Google.") from None
    if response.status_code != 200:
        raise HTTPException(status_code=502, detail="Google rejected the sign-in. Please reconnect.")
    return response.json()


def save_tokens(db: DbSession, user_id: int, tokens: dict) -> None:
    """Insert or update the user's Google tokens."""
    row = db.get(GoogleToken, user_id) or GoogleToken(user_id=user_id)
    row.access_token = tokens["access_token"]
    # Google only sends a refresh token the first time, so keep the old one if there's no new one.
    row.refresh_token = tokens.get("refresh_token") or row.refresh_token
    row.expires_at = datetime.now(timezone.utc) + timedelta(seconds=int(tokens.get("expires_in", 3600)))
    db.add(row)
    db.commit()


def valid_access_token(db: DbSession, user_id: int) -> str:
    """Return a working access token for this user, refreshing it first if it has expired."""
    row = db.get(GoogleToken, user_id)
    if row is None:
        raise HTTPException(status_code=409, detail="Connect Google Calendar first.")
    # Refresh a minute early so the token doesn't expire mid-request.
    if row.expires_at > datetime.now(timezone.utc) + timedelta(minutes=1):
        return row.access_token
    if not row.refresh_token:
        raise HTTPException(status_code=409, detail="Your Google connection expired. Please reconnect.")
    settings = google_settings()
    tokens = call_google_token_endpoint({
        "client_id": settings["client_id"],
        "client_secret": settings["client_secret"],
        "refresh_token": row.refresh_token,
        "grant_type": "refresh_token",
    })
    save_tokens(db, user_id, tokens)
    return tokens["access_token"]


@router.get("/auth/google/status", response_model=GoogleStatus)
def google_status(db: DbSession, user: CurrentUser):
    """GET /auth/google/status: is Google set up on the server, and has this user connected it?"""
    configured = bool(os.environ.get("GOOGLE_CLIENT_ID") and os.environ.get("GOOGLE_CLIENT_SECRET"))
    try:
        connected = db.get(GoogleToken, user.id) is not None
    except SQLAlchemyError:
        raise database_error() from None
    return GoogleStatus(configured=configured, connected=connected)


@router.get("/auth/google/start")
def google_start(user: CurrentUser):
    """GET /auth/google/start: return the Google sign-in URL the browser should go to."""
    settings = google_settings()
    params = {
        "client_id": settings["client_id"],
        "redirect_uri": settings["redirect_uri"],
        "response_type": "code",
        "scope": settings["scope"],
        "access_type": "offline",  # ask for a refresh token too
        "prompt": "consent",
        "state": make_state(user.id),
    }
    return {"url": f"{AUTH_URL}?{urlencode(params)}"}


@router.get("/auth/google/callback")
def google_callback(
    db: DbSession,
    state: str,
    code: str | None = None,
    error: str | None = Query(default=None),
):
    """GET /auth/google/callback: Google sends the browser here after sign-in.

    Swap the one-time code for tokens, save them, and send the browser back to the dashboard.
    """
    user_id = read_state(state)
    if error or not code:
        # The user clicked "Cancel" on Google's page.
        return RedirectResponse(frontend_url("cancelled"))
    settings = google_settings()
    tokens = call_google_token_endpoint({
        "client_id": settings["client_id"],
        "client_secret": settings["client_secret"],
        "code": code,
        "redirect_uri": settings["redirect_uri"],
        "grant_type": "authorization_code",
    })
    try:
        save_tokens(db, user_id, tokens)
    except SQLAlchemyError:
        db.rollback()
        raise database_error() from None
    return RedirectResponse(frontend_url("connected"))


@router.delete("/auth/google", status_code=204)
def google_disconnect(db: DbSession, user: CurrentUser):
    """DELETE /auth/google: forget this user's Google tokens."""
    try:
        row = db.get(GoogleToken, user.id)
        if row is not None:
            db.delete(row)
            db.commit()
    except SQLAlchemyError:
        db.rollback()
        raise database_error() from None


@router.post("/tasks/{task_id}/calendar", response_model=CalendarEvent)
def add_task_to_calendar(task_id: Annotated[int, Path(ge=1, le=2**31 - 1)], db: DbSession, user: CurrentUser):
    """POST /tasks/{id}/calendar: create a 30-minute event on the user's Google Calendar at the due date.

    404 if the task isn't theirs, 422 if it has no due date, 409 if Google isn't connected.
    """
    try:
        task = db.scalar(select(Task).where(Task.id == task_id, Task.user_id == user.id))
    except SQLAlchemyError:
        raise database_error() from None
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found.")
    if task.due_date is None:
        raise HTTPException(status_code=422, detail="Add a due date before adding it to your calendar.")

    # Already added? Don't make a duplicate event.
    if task.google_event_id:
        return CalendarEvent(task_id=task.id, event_id=task.google_event_id)

    access_token = valid_access_token(db, user.id)
    event = {
        "summary": f"Taskly: {task.title}",
        "description": task.description or "",
        "start": {"dateTime": task.due_date.isoformat()},
        "end": {"dateTime": (task.due_date + timedelta(minutes=30)).isoformat()},
    }
    try:
        response = httpx.post(EVENTS_URL, headers={"Authorization": f"Bearer {access_token}"}, json=event, timeout=10)
    except httpx.HTTPError:
        raise HTTPException(status_code=502, detail="Could not reach Google Calendar.") from None
    if response.status_code == 401:
        raise HTTPException(status_code=409, detail="Your Google connection expired. Please reconnect.")
    if response.status_code >= 400:
        raise HTTPException(status_code=502, detail="Google Calendar rejected the event.")
    data = response.json()

    # Remember the event id so deleting the task can delete the event too.
    task.google_event_id = data.get("id")
    try:
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        raise database_error() from None
    return CalendarEvent(task_id=task.id, event_id=data.get("id", ""), html_link=data.get("htmlLink"))


def remove_calendar_event(db: DbSession, user_id: int, event_id: str | None) -> None:
    """Delete a task's Google Calendar event, if it has one.

    Called when the task is deleted. This is best effort: if Google is down or the
    user disconnected Google, the task is still deleted and the event just stays.
    """
    if not event_id:
        return
    try:
        access_token = valid_access_token(db, user_id)
        httpx.delete(f"{EVENTS_URL}/{event_id}", headers={"Authorization": f"Bearer {access_token}"}, timeout=10)
    except (HTTPException, httpx.HTTPError, SQLAlchemyError):
        pass


def update_calendar_event(db: DbSession, user_id: int, task: Task) -> None:
    """Move a task's Google Calendar event to match the task after it's edited.

    Called when the task is updated. If the due date was removed, the event is deleted.
    Best effort like remove_calendar_event: the task edit still saves if Google fails.
    """
    if not task.google_event_id:
        return
    if task.due_date is None:
        remove_calendar_event(db, user_id, task.google_event_id)
        task.google_event_id = None
        return
    changes = {
        "summary": f"Taskly: {task.title}",
        "description": task.description or "",
        "start": {"dateTime": task.due_date.isoformat()},
        "end": {"dateTime": (task.due_date + timedelta(minutes=30)).isoformat()},
    }
    try:
        access_token = valid_access_token(db, user_id)
        httpx.patch(
            f"{EVENTS_URL}/{task.google_event_id}",
            headers={"Authorization": f"Bearer {access_token}"},
            json=changes,
            timeout=10,
        )
    except (HTTPException, httpx.HTTPError, SQLAlchemyError):
        pass
