import os
from pathlib import Path
from typing import Annotated

from dotenv import load_dotenv
from fastapi import Depends, HTTPException
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

load_dotenv(Path(__file__).resolve().parents[1] / ".env")

database_url = os.getenv("DATABASE_URL")
if not database_url:
    raise RuntimeError("Set DATABASE_URL in the environment or backend/.env.")
try:
    parsed_url = make_url(database_url)
except Exception:
    raise RuntimeError("DATABASE_URL must be a valid PostgreSQL URL.") from None
if parsed_url.drivername != "postgresql+psycopg":
    raise RuntimeError("DATABASE_URL must use the postgresql+psycopg driver.")

engine = create_engine(parsed_url, pool_pre_ping=True, connect_args={"connect_timeout": 3})
SessionLocal = sessionmaker(bind=engine)


# Parent class for every database table model.
class Base(DeclarativeBase):
    pass


# Open a database session for one request and close it when the request ends.
def get_db():
    with SessionLocal() as session:
        yield session

DbSession = Annotated[Session, Depends(get_db)]


# Build the 503 error returned when the database can't be reached.
def database_error() -> HTTPException:
    return HTTPException(status_code=503, detail="Database unavailable. Please try again later.")
