from datetime import datetime, timezone

from sqlalchemy import Column, Enum as SAEnum, Text
from sqlmodel import Field, Relationship, SQLModel

from app.models.enums import TaskPriority, TaskStatus


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class User(SQLModel, table=True):
    __tablename__ = "user"

    id: int | None = Field(default=None, primary_key=True)
    email: str = Field(index=True, unique=True, max_length=255)
    full_name: str = Field(max_length=150)
    hashed_password: str = Field(max_length=255)
    is_active: bool = Field(default=True)
    created_at: datetime = Field(default_factory=utc_now)
    projects: list["Project"] = Relationship(back_populates="owner")
    assigned_tasks: list["Task"] = Relationship(
        back_populates="assignee",
        sa_relationship_kwargs={
            "foreign_keys": "Task.assignee_id",
        },
    )


class Project(SQLModel, table=True):
    __tablename__ = "project"

    id: int | None = Field(
        default=None,
        primary_key=True,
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
    __tablename__ = "task"

    id: int | None = Field(
        default=None,
        primary_key=True,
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
        sa_column=Column(
            SAEnum(
                TaskStatus,
                values_callable=lambda enum_cls: [
                    item.value for item in enum_cls
                ],
                native_enum=False,
            ),
            nullable=False,
            default=TaskStatus.TODO,
        ),
    )

    priority: TaskPriority = Field(
        default=TaskPriority.MEDIUM,
        sa_column=Column(
            SAEnum(
                TaskPriority,
                values_callable=lambda enum_cls: [
                    item.value for item in enum_cls
                ],
                native_enum=False,
            ),
            nullable=False,
            default=TaskPriority.MEDIUM,
        ),
    )

    project_id: int = Field(
        foreign_key="project.id",
        index=True,
    )

    assignee_id: int | None = Field(
        default=None,
        foreign_key="user.id",
        index=True,
    )

    created_at: datetime = Field(
        default_factory=utc_now,
    )

    updated_at: datetime = Field(
        default_factory=utc_now,
        sa_column_kwargs={"onupdate": utc_now},
    )

    project: Project = Relationship(
        back_populates="tasks",
    )

    assignee: User | None = Relationship(
        back_populates="assigned_tasks",
        sa_relationship_kwargs={
            "foreign_keys": "Task.assignee_id",
        },
    )
