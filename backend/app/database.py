from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings

settings = get_settings()


def get_database_url() -> str:
    if settings.database_url:
        return settings.database_url
    settings.database_path.parent.mkdir(parents=True, exist_ok=True)
    return f"sqlite:///{settings.database_path}"


database_url = get_database_url()
connect_args = {"check_same_thread": False} if database_url.startswith("sqlite") else {}
engine = create_engine(database_url, connect_args=connect_args, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


class Base(DeclarativeBase):
    pass


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Create schema only for local/test; staging and prod use Alembic migrations."""
    if settings.app_env not in ("local", "test"):
        return
    from app import models  # noqa: F401

    Base.metadata.create_all(bind=engine)
