"""Database engine, session management, and schema bootstrap."""

from __future__ import annotations

from collections.abc import Generator
from typing import Any

from fastapi import Request
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from services.shared.models import Base


def create_db_engine(database_url: str) -> Engine:
    """Create SQLAlchemy engine with SQLite thread-safety args when needed."""
    connect_args: dict[str, Any] = {}
    if database_url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
    return create_engine(database_url, connect_args=connect_args, future=True)


def init_db(engine: Engine) -> sessionmaker[Session]:
    """Create tables idempotently and return a bound sessionmaker."""
    Base.metadata.create_all(bind=engine)
    return sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def get_db(request: Request) -> Generator[Session, None, None]:
    """Yield a scoped SQLAlchemy Session bound to app.state.session_factory."""
    factory: sessionmaker[Session] = request.app.state.session_factory
    with factory() as session:
        yield session
