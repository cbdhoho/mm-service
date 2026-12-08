"""DB 연결 (SQLAlchemy). SQLite 와 PostgreSQL 에서 같은 코드로 동작한다."""
from __future__ import annotations

from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from . import config

_is_sqlite = config.DATABASE_URL.startswith("sqlite")
if _is_sqlite and ":///" in config.DATABASE_URL and ":memory:" not in config.DATABASE_URL:
    Path(config.DATABASE_URL.split(":///", 1)[1]).parent.mkdir(parents=True, exist_ok=True)

engine = create_engine(config.DATABASE_URL, connect_args={"check_same_thread": False} if _is_sqlite else {},
                       pool_pre_ping=not _is_sqlite)

if _is_sqlite:
    @event.listens_for(engine, "connect")
    def _enable_foreign_keys(dbapi_connection, _record):       # SQLite 는 외래 키 검사가 기본으로 꺼져 있다
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def init_db() -> None:
    from . import models  # noqa: F401  (테이블 정의를 불러와야 만들어진다)
    Base.metadata.create_all(engine)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
