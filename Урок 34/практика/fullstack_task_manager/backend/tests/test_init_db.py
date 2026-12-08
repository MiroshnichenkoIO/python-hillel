from sqlalchemy import inspect
from sqlmodel import create_engine

from app.core import init_db


def test_create_db_and_tables(monkeypatch):
    engine = create_engine("sqlite://")
    monkeypatch.setattr(init_db, "engine", engine)
    init_db.create_db_and_tables()
    tables = set(inspect(engine).get_table_names())
    assert tables == {"user", "project", "task"}


def test_database_url_is_absolute():
    from app.core.config import BASE_DIR, settings

    expected = (BASE_DIR / "task_manager.db").as_posix()
    assert settings.DATABASE_URL == f"sqlite:///{expected}"
