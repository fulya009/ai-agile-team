"""Database setup.

Defaults to a local SQLite file so the project runs with zero setup. Point it
at Postgres by setting DATABASE_URL, e.g.

    DATABASE_URL=postgresql+psycopg2://user:pass@localhost:5432/aiagile

The ORM models are the same either way -- SQLAlchemy handles the dialect.
"""

from __future__ import annotations

import os

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from .models import Base

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./aiagile.db")

# Some hosts (Render, Heroku) hand out the deprecated "postgres://" scheme,
# which SQLAlchemy 2.0 rejects. Normalize it.
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = "postgresql+psycopg2://" + DATABASE_URL[len("postgres://"):]
elif DATABASE_URL.startswith("postgresql://"):
    DATABASE_URL = "postgresql+psycopg2://" + DATABASE_URL[len("postgresql://"):]

_connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=_connect_args, future=True)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False, future=True)


def init_db() -> None:
    Base.metadata.create_all(engine)


def get_session():
    """FastAPI dependency: yields a session and closes it."""
    with SessionLocal() as session:
        yield session


def session_scope() -> Session:
    """A plain session for use outside request handlers (e.g. background tasks)."""
    return SessionLocal()
