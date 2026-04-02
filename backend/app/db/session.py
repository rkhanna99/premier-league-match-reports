from collections.abc import Generator
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlmodel import Session, SQLModel, create_engine

from app.core.config import settings
from app.models import GeneratedArticle, LineupEntry, Match, MatchEvent, MatchStat


def _sqlite_file_path(database_url: str) -> Path | None:
    if not database_url.startswith("sqlite:///"):
        return None

    return Path(database_url.removeprefix("sqlite:///"))


def build_engine(database_url: str | None = None) -> Engine:
    resolved_database_url = database_url or settings.database_url
    sqlite_path = _sqlite_file_path(resolved_database_url)

    if sqlite_path is not None and sqlite_path != Path(":memory:"):
        sqlite_path.parent.mkdir(parents=True, exist_ok=True)

    connect_args = {"check_same_thread": False} if resolved_database_url.startswith("sqlite") else {}
    return create_engine(resolved_database_url, echo=settings.debug, connect_args=connect_args)


engine = build_engine()


def configure_engine(database_url: str | None = None) -> None:
    global engine
    engine = build_engine(database_url)


def get_engine() -> Engine:
    return engine


def _apply_sqlite_compatibility_migrations(target_engine: Engine) -> None:
    if target_engine.url.get_backend_name() != "sqlite":
        return

    with target_engine.begin() as connection:
        existing_columns = {
            row[1] for row in connection.exec_driver_sql("PRAGMA table_info(matches)").fetchall()
        }

        if "home_manager" not in existing_columns:
            connection.execute(text("ALTER TABLE matches ADD COLUMN home_manager TEXT"))

        if "away_manager" not in existing_columns:
            connection.execute(text("ALTER TABLE matches ADD COLUMN away_manager TEXT"))


def create_db_and_tables(target_engine: Engine | None = None) -> None:
    active_engine = target_engine or get_engine()
    SQLModel.metadata.create_all(active_engine)
    _apply_sqlite_compatibility_migrations(active_engine)


def get_session() -> Generator[Session, None, None]:
    with Session(get_engine()) as session:
        yield session
