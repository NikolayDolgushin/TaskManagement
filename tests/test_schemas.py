import pytest
from pydantic import ValidationError

from app.modules.projects.schemas import ProjectCreate, ProjectUpdate
from app.modules.tasks.models import TaskPriority, TaskStatus
from app.modules.tasks.schemas import TaskCreate, TaskUpdate


def test_task_create_valid():
    task = TaskCreate(
        title="  Test task  ",
        priority=TaskPriority.HIGH,
    )

    assert task.title == "Test task"
    assert task.priority == TaskPriority.HIGH


def test_task_create_empty_title():
    with pytest.raises(ValidationError):
        TaskCreate(title="   ")


def test_task_create_invalid_priority():
    with pytest.raises(ValidationError):
        TaskCreate(
            title="Task",
            priority="VERY_HIGH",
        )


def test_task_update_empty_payload():
    with pytest.raises(ValidationError):
        TaskUpdate()


def test_task_update_null_title():
    with pytest.raises(ValidationError):
        TaskUpdate(title=None)


def test_task_update_null_status():
    with pytest.raises(ValidationError):
        TaskUpdate(status=None)


def test_task_update_null_priority():
    with pytest.raises(ValidationError):
        TaskUpdate(priority=None)


def test_task_update_null_assignee():
    task = TaskUpdate(assignee_id=None)

    assert "assignee_id" in task.model_fields_set
    assert task.assignee_id is None


def test_task_update_status_valid():
    task = TaskUpdate(status=TaskStatus.IN_PROGRESS)

    assert task.status == TaskStatus.IN_PROGRESS


def test_project_create_empty_name():
    with pytest.raises(ValidationError):
        ProjectCreate(name="   ")


def test_project_update_empty_payload():
    with pytest.raises(ValidationError):
        ProjectUpdate()


def test_project_update_null_name():
    with pytest.raises(ValidationError):
        ProjectUpdate(name=None)


def test_project_update_valid():
    project = ProjectUpdate(name="  New project  ")

    assert project.name == "New project"
