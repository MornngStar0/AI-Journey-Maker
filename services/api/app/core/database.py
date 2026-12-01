from collections.abc import Generator
from contextlib import contextmanager
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import JSON, MetaData, create_engine, event, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import get_settings

NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}

JSONType = JSON().with_variant(JSONB(), "postgresql")


def utcnow() -> datetime:
    return datetime.now(UTC)


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


def build_engine(database_url: str | None = None) -> Engine:
    settings = get_settings()
    url = database_url or settings.DATABASE_URL
    is_sqlite = url.startswith("sqlite")
    kwargs: dict[str, Any] = {"pool_pre_ping": True}
    if is_sqlite:
        kwargs["connect_args"] = {"check_same_thread": False}
    else:
        kwargs["pool_size"] = settings.DATABASE_POOL_SIZE
        kwargs["max_overflow"] = settings.DATABASE_MAX_OVERFLOW

    eng = create_engine(url, **kwargs)
    if is_sqlite:
        @event.listens_for(eng, "connect")
        def _set_sqlite_pragma(dbapi_connection: Any, _: Any) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()
    return eng


engine = build_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def reconfigure_database(database_url: str | None = None) -> None:
    """Dispose current engine and rebind SessionLocal (used in tests and dynamic configs)."""
    global engine
    engine.dispose()
    engine = build_engine(database_url)
    SessionLocal.configure(bind=engine)


def set_rls_org_context(db: Session, organization_id: UUID | str | None, bypass: bool = False) -> None:
    """Set transaction-local PostgreSQL RLS context variables when running on PostgreSQL."""
    if db.bind and db.bind.dialect.name == "postgresql":
        if bypass:
            db.execute(text("SET LOCAL app.rls_bypass = 'true'"))
        else:
            db.execute(text("SET LOCAL app.rls_bypass = 'false'"))
        if organization_id is not None:
            db.execute(text("SELECT set_config('app.current_org_id', :org_id, true)"), {"org_id": str(organization_id)})


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@contextmanager
def db_session_scope(organization_id: UUID | str | None = None, bypass_rls: bool = False) -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        set_rls_org_context(db, organization_id, bypass=bypass_rls)
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
