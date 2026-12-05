from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


# The users table: one row per account, with a hashed password and a role (user or admin).
class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    email: Mapped[str] = mapped_column(String(320), unique=True, nullable=False)
    password_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    role: Mapped[str] = mapped_column(String(50), default="user", server_default="user", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    seed_key: Mapped[str | None] = mapped_column(String(100), unique=True, nullable=True)
    tasks: Mapped[list["Task"]] = relationship(back_populates="user")


# The tasks table: one row per task, linked to the user who owns it.
class Task(Base):
    __tablename__ = "tasks"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(50), default="todo", nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    due_date: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    seed_key: Mapped[str | None] = mapped_column(String(100), unique=True, nullable=True)
    # Id of the Google Calendar event made for this task (None if it was never added).
    google_event_id: Mapped[str | None] = mapped_column(String(1024), nullable=True)
    user: Mapped[User | None] = relationship(back_populates="tasks")


class GoogleToken(Base):
    """A user's Google Calendar login, saved after they click "Connect Google Calendar".

    One row per user. The refresh token lets us get new access tokens later
    without asking the user to sign in to Google again.
    """

    __tablename__ = "google_tokens"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    access_token: Mapped[str] = mapped_column(Text, nullable=False)
    refresh_token: Mapped[str | None] = mapped_column(Text, nullable=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
