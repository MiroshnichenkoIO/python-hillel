import datetime
import os

from sqlalchemy import Column, DateTime, Integer, String, create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

DB_USER = os.getenv("DB_USER", "app_user")
DB_PASSWORD = os.getenv("DB_PASSWORD", "secret_password")
DB_HOST = os.getenv("DB_HOST", "db")
DB_PORT = os.getenv("DB_PORT", "5432")
DB_NAME = os.getenv("DB_NAME", "app_db")

SQLALCHEMY_DATABASE_URL = (
    f"postgresql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
)

engine = create_engine(SQLALCHEMY_DATABASE_URL)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class VisitLog(Base):
    """Візит."""

    __tablename__ = "visit_logs"

    id = Column(Integer, primary_key=True, index=True)
    client_ip = Column(String, nullable=True)
    visited_at = Column(DateTime, default=datetime.datetime.utcnow)


def init_db() -> None:
    """Таблиці."""
    Base.metadata.create_all(bind=engine)

