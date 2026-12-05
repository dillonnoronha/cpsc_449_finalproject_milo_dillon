from contextlib import asynccontextmanager
from typing import Annotated

from anyio import from_thread
from fastapi import FastAPI, HTTPException, Path, Request, Response, status
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from . import admin, analytics, google_calendar, holidays, register, reminders
from .google_calendar import remove_calendar_event, update_calendar_event
from .auth import CurrentUser, login, router as auth_router
from .config import frontend_origins
from .database import DbSession, database_error, engine
from .models import Task
from .schemas import TaskCreate, TaskResponse
from .task_events import publish_task_change, router as task_events_router


# Run when the app starts and stops; on shutdown, close all database connections.
@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    engine.dispose()


app = FastAPI(title="Taskly API", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=frontend_origins(),
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)
app.include_router(auth_router)
app.include_router(task_events_router)
app.include_router(admin.router)  # Dillon: GET /admin/users (admin only)
app.include_router(holidays.router)  # Dillon: Nager.Date public holidays
app.include_router(reminders.router)  # Dillon: Resend reminder emails
app.include_router(register.router)  # POST /auth/register (sign up)
app.include_router(analytics.router)  # GET /analytics (task stats)
app.include_router(google_calendar.router)  # Google Calendar (OAuth 2.0)
TaskId = Annotated[int, Path(ge=1, le=2**31 - 1)]


# Turn validation errors into 422 responses (with a generic message for bad login requests).
@app.exception_handler(RequestValidationError)
async def validate_request(request: Request, exc: RequestValidationError):
    if request.scope.get("endpoint") is login:
        return JSONResponse(status_code=422, content={"detail": "Invalid login request."})
    return await request_validation_exception_handler(request, exc)


# GET /: simple check that the API is running.
@app.get("/")
def root():
    return {"message": "Taskly API is running"}


# GET /health/db: run a tiny query to prove the database is reachable (503 if not).
@app.get("/health/db")
def database_health(db: DbSession):
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError:
        raise database_error() from None
    return {"status": "ok", "database": "connected"}


# Save the current changes to the database, turning database errors into 422 or 503 responses.
def commit_task(db: DbSession) -> None:
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=422, detail="Task data violates a database constraint.") from None
    except SQLAlchemyError:
        db.rollback()
        raise database_error() from None


# Find a task that belongs to this user, or answer 404 (also used to lock the row before edits).
def owned_task(task_id: int, user_id: int, db: DbSession, *, for_write: bool = False) -> Task:
    query = select(Task).where(Task.id == task_id, Task.user_id == user_id)
    if for_write:
        query = query.with_for_update()
    try:
        task = db.scalar(query)
    except SQLAlchemyError:
        raise database_error() from None
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found.")
    return task


# POST /tasks: create a new task owned by the signed-in user and notify their live clients.
@app.post("/tasks", response_model=TaskResponse, status_code=status.HTTP_201_CREATED)
def create_task(payload: TaskCreate, db: DbSession, user: CurrentUser):
    task = Task(**payload.model_dump(), user_id=user.id)
    db.add(task)
    try:
        db.flush()
        result = TaskResponse.model_validate(task)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=422, detail="Task data violates a database constraint.") from None
    except SQLAlchemyError:
        db.rollback()
        raise database_error() from None
    owner_id = user.id
    commit_task(db)
    from_thread.run_sync(publish_task_change, owner_id)
    return result


# GET /tasks: list all of the signed-in user's tasks, ordered by id.
@app.get("/tasks", response_model=list[TaskResponse])
def list_tasks(db: DbSession, user: CurrentUser):
    try:
        return db.scalars(select(Task).where(Task.user_id == user.id).order_by(Task.id)).all()
    except SQLAlchemyError:
        raise database_error() from None


# GET /tasks/{id}: return one of the signed-in user's tasks.
@app.get("/tasks/{task_id}", response_model=TaskResponse)
def read_task(task_id: TaskId, db: DbSession, user: CurrentUser):
    return owned_task(task_id, user.id, db)


# PUT /tasks/{id}: replace a task's title, description, status, and due date.
@app.put("/tasks/{task_id}", response_model=TaskResponse)
def update_task(task_id: TaskId, payload: TaskCreate, db: DbSession, user: CurrentUser):
    task = owned_task(task_id, user.id, db, for_write=True)
    task.title = payload.title
    task.description = payload.description
    task.status = payload.status
    task.due_date = payload.due_date
    update_calendar_event(db, user.id, task)  # move its Google Calendar event too
    result = TaskResponse.model_validate(task)
    owner_id = user.id
    commit_task(db)
    from_thread.run_sync(publish_task_change, owner_id)
    return result


# DELETE /tasks/{id}: delete one of the user's tasks (and its Google Calendar event, if any).
@app.delete("/tasks/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(task_id: TaskId, db: DbSession, user: CurrentUser):
    task = owned_task(task_id, user.id, db, for_write=True)
    remove_calendar_event(db, user.id, task.google_event_id)  # also delete its Google Calendar event
    db.delete(task)
    owner_id = user.id
    commit_task(db)
    from_thread.run_sync(publish_task_change, owner_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
