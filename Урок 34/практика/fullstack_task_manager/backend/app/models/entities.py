from datetime import datetime, timezone
from sqlalchemy import Column, Enum as SAEnum, Text
from sqlmodel import Field, Relationship, SQLModel
from app.models.enums import TaskPriority, TaskStatus


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class User(SQLModel, table=True):
    __tablename__ = 'user'

    id: int | None = Field(default=None, primary_key=True)
    email: str = Field(index=True, unique=True, max_length=255)
    full_name: str = Field(max_length=150)
    hashed_password: str = Field(max_length=255)
    is_active: bool = Field(default=True)
    created_at: datetime = Field(default_factory=utc_now)
    projects: list["Project"] = Relationship(back_populates="owner")
    assigned_tasks: list["Task"] = Relationship(back_populates="assignne",
                                                sa_relationship_kwargs={
                                                    "foreign_key": "Task.assignee_id",
                                                },
                                                )


class Project(SQLModel, table=True):
    __tablename__ = 'project'
    id: int | None = Field(
        default=None,
        primary_key=True
    )

    name: str = Field(
        max_length=200,
        index=True,
    )

    description: str | None = Field(
        default=None,
        sa_column=Column(Text, nullable=True),
    )

    owner_id: int = Field(
        foreign_key="user.id",
        index=True,
    )

    created_at: datetime = Field(
        default_factory=utc_now,
    )

    owner: User = Relationship(
        back_populates="projects",
    )

    tasks: list["Task"] = Relationship(
        back_populates="project",
    )


class Task(SQLModel, table=True):
    __tablename__ = 'task'

    id: int | None = Field(
        default=None,
        primary_key=True
    )
    title: str = Field(
        max_length=200,
        index=True,
    )

    description: str | None = Field(
        default=None,
        sa_column=Column(Text, nullable=True),
    )

    status: TaskStatus = Field(
        default=TaskStatus.TODO,
        as_column=Column(
            SAEnum(TaskStatus,
                   values_callable=lambda enum_cls: [
                       item.value for item in enum_cls
                   ],
                   native_enum=False,
                   ),
            nullable=False,
            dafault=TaskStatus.TODO,
        ),
    )
