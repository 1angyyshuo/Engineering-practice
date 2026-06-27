"""Metadata database engine + session factory (SQLite)."""
from __future__ import annotations

from contextlib import contextmanager
from typing import Iterator

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from litequery.config import get_settings


class Base(DeclarativeBase):
    pass


_engine: Engine | None = None
_SessionLocal: sessionmaker[Session] | None = None


def _make_engine() -> Engine:
    s = get_settings()
    return create_engine(
        f"sqlite:///{s.meta_db_path}",
        echo=False,
        future=True,
        connect_args={"check_same_thread": False},
    )


def get_engine() -> Engine:
    global _engine
    if _engine is None:
        _engine = _make_engine()
    return _engine


def get_sessionmaker() -> sessionmaker[Session]:
    global _SessionLocal
    if _SessionLocal is None:
        _SessionLocal = sessionmaker(
            bind=get_engine(), autoflush=False, autocommit=False, future=True
        )
    return _SessionLocal


def reset_engine() -> None:
    """Drop cached engine/sessionmaker (used by tests that swap the DB path)."""
    global _engine, _SessionLocal
    if _engine is not None:
        _engine.dispose()
    _engine = None
    _SessionLocal = None


@contextmanager
def session_scope() -> Iterator[Session]:
    sm = get_sessionmaker()
    sess = sm()
    try:
        yield sess
        sess.commit()
    except Exception:
        sess.rollback()
        raise
    finally:
        sess.close()


def get_db() -> Iterator[Session]:
    """FastAPI dependency."""
    sm = get_sessionmaker()
    sess = sm()
    try:
        yield sess
    finally:
        sess.close()
