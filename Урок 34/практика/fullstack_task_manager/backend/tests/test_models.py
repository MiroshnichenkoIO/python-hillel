import pytest
from sqlalchemy import text
from sqlmodel import Session, SQLModel, create_engine

from app.models.entities import Project, Task, User
from app.models.enums import TaskPriority, TaskStatus


@pytest.fixture
def session():
    engine = create_engine("sqlite://")
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        yield session


def make_task(session):
    user = User(email="a@example.com", full_name="Test", hashed_password="x")
    project = Project(name="Diploma", owner=user)
    task = Task(title="First", project=project, assignee=user)
    session.add(task)
    session.commit()
    session.refresh(task)
    return task


def test_task_defaults(session):
    task = make_task(session)
    assert task.status == TaskStatus.TODO
    assert task.priority == TaskPriority.MEDIUM


def test_enums_stored_as_values(session):
    make_task(session)
    row = session.exec(text("SELECT status, priority FROM task")).one()
    assert tuple(row) == ("todo", "medium")


def test_relationships_both_sides(session):
    task = make_task(session)
    user = task.assignee
    assert task.project.owner is user
    assert [t.title for t in user.assigned_tasks] == ["First"]
    assert [p.name for p in user.projects] == ["Diploma"]


def test_updated_at_changes_on_update(session):
    task = make_task(session)
    before = task.updated_at
    task.title = "Edited"
    session.add(task)
    session.commit()
    session.refresh(task)
    assert task.updated_at > before
