from sqlmodel import SQLModel

from app.core.database import engine
from app.models.entities import Project, Task, User  # noqa: F401


def create_db_and_tables() -> None:
    SQLModel.metadata.create_all(engine)
    print("DB tables created")


if __name__ == "__main__":
    create_db_and_tables()
