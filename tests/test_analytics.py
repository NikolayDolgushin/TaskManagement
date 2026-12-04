import uuid
from datetime import UTC, datetime, timedelta

import pytest

from app.modules.projects.models import ProjectMember
from app.modules.tasks.models import Task, TaskPriority, TaskStatus

BASE_URL = "/api/v1/projects"


def make_task(
    project_id,
    creator_id,
    title,
    *,
    status=TaskStatus.TODO,
    priority=TaskPriority.MEDIUM,
    assignee_id=None,
    due_date=None,
):
    return Task(
        project_id=project_id,
        creator_id=creator_id,
        title=title,
        status=status,
        priority=priority,
        assignee_id=assignee_id,
        due_date=due_date,
    )


async def save_tasks(db_session, tasks):
    db_session.add_all(tasks)
    await db_session.commit()

@pytest.mark.status_codes(200)
@pytest.mark.asyncio
async def test_project_overview(client, db_session, project, test_users):
    owner = test_users["owner"]
    member = test_users["member"]

    now = datetime.now(UTC)

    tasks = [
        make_task(
            project.id,
            owner.id,
            "Completed task",
            status=TaskStatus.DONE,
            priority=TaskPriority.HIGH,
            assignee_id=owner.id,
            due_date=now - timedelta(days=2),
        ),
        make_task(
            project.id,
            owner.id,
            "Overdue task",
            status=TaskStatus.IN_PROGRESS,
            priority=TaskPriority.MEDIUM,
            assignee_id=member.id,
            due_date=now - timedelta(days=1),
        ),
        make_task(
            project.id,
            owner.id,
            "Unassigned task",
            status=TaskStatus.TODO,
            priority=TaskPriority.LOW,
            due_date=now + timedelta(days=2),
        ),
        make_task(
            project.id,
            owner.id,
            "High priority task",
            status=TaskStatus.TODO,
            priority=TaskPriority.HIGH,
            assignee_id=member.id,
        ),
    ]

    await save_tasks(db_session, tasks)

    response = await client.get(f"{BASE_URL}/{project.id}/analytics/overview")

    assert response.status_code == 200

    data = response.json()

    assert data == {
        "project_id": str(project.id),
        "total_tasks": 4,
        "completed_tasks": 1,
        "in_progress_tasks": 1,
        "todo_tasks": 2,
        "overdue_tasks": 1,
        "unassigned_tasks": 1,
        "high_priority_tasks": 2,
        "completion_rate": 25.0,
    }

@pytest.mark.status_codes(200)
@pytest.mark.asyncio
async def test_project_task_analytics(
    client,
    db_session,
    project,
    test_users,
):
    owner = test_users["owner"]
    member = test_users["member"]

    now = datetime.now(UTC)

    tasks = [
        make_task(
            project.id,
            owner.id,
            "Todo low",
            status=TaskStatus.TODO,
            priority=TaskPriority.LOW,
            assignee_id=member.id,
        ),
        make_task(
            project.id,
            owner.id,
            "Todo high",
            status=TaskStatus.TODO,
            priority=TaskPriority.HIGH,
        ),
        make_task(
            project.id,
            owner.id,
            "In progress medium",
            status=TaskStatus.IN_PROGRESS,
            priority=TaskPriority.MEDIUM,
            assignee_id=member.id,
            due_date=now - timedelta(days=1),
        ),
        make_task(
            project.id,
            owner.id,
            "Done high",
            status=TaskStatus.DONE,
            priority=TaskPriority.HIGH,
            assignee_id=owner.id,
        ),
    ]

    await save_tasks(db_session, tasks)

    response = await client.get(f"{BASE_URL}/{project.id}/analytics/tasks")

    assert response.status_code == 200

    data = response.json()

    assert data == {
        "project_id": str(project.id),
        "total_tasks": 4,
        "statuses": {
            "todo": 2,
            "in_progress": 1,
            "done": 1,
        },
        "priorities": {
            "low": 1,
            "medium": 1,
            "high": 2,
        },
        "overdue_tasks": 1,
        "unassigned_tasks": 1,
    }

@pytest.mark.status_codes(200)
@pytest.mark.asyncio
async def test_project_member_analytics(
    client,
    db_session,
    project,
    test_users,
):
    owner = test_users["owner"]
    member = test_users["member"]
    outsider = test_users["outsider"]

    # Добавляем третьего участника без назначенных задач.
    db_session.add(
        ProjectMember(
            project_id=project.id,
            user_id=outsider.id,
            role="MEMBER",
        )
    )

    now = datetime.now(UTC)

    tasks = [
        make_task(
            project.id,
            owner.id,
            "Owner completed",
            status=TaskStatus.DONE,
            assignee_id=owner.id,
        ),
        make_task(
            project.id,
            owner.id,
            "Member in progress",
            status=TaskStatus.IN_PROGRESS,
            assignee_id=member.id,
            due_date=now - timedelta(days=1),
        ),
        make_task(
            project.id,
            owner.id,
            "Member todo",
            status=TaskStatus.TODO,
            assignee_id=member.id,
        ),
        make_task(
            project.id,
            owner.id,
            "Unassigned",
        ),
    ]

    await save_tasks(db_session, tasks)

    response = await client.get(f"{BASE_URL}/{project.id}/analytics/members")

    assert response.status_code == 200

    data = response.json()

    members = {item["user_id"]: item for item in data}

    assert len(members) == 3

    owner_data = members[str(owner.id)]
    assert owner_data["total_tasks"] == 1
    assert owner_data["completed_tasks"] == 1
    assert owner_data["in_progress_tasks"] == 0
    assert owner_data["todo_tasks"] == 0
    assert owner_data["overdue_tasks"] == 0

    member_data = members[str(member.id)]
    assert member_data["total_tasks"] == 2
    assert member_data["completed_tasks"] == 0
    assert member_data["in_progress_tasks"] == 1
    assert member_data["todo_tasks"] == 1
    assert member_data["overdue_tasks"] == 1

    outsider_data = members[str(outsider.id)]
    assert outsider_data["total_tasks"] == 0
    assert outsider_data["completed_tasks"] == 0
    assert outsider_data["in_progress_tasks"] == 0
    assert outsider_data["todo_tasks"] == 0
    assert outsider_data["overdue_tasks"] == 0

@pytest.mark.status_codes(200)
@pytest.mark.asyncio
async def test_project_deadline_analytics(
    client,
    db_session,
    project,
    test_users,
):
    owner = test_users["owner"]
    now = datetime.now(UTC)

    tasks = [
        make_task(
            project.id,
            owner.id,
            "Overdue",
            status=TaskStatus.IN_PROGRESS,
            due_date=now - timedelta(days=2),
        ),
        make_task(
            project.id,
            owner.id,
            "Due today",
            status=TaskStatus.TODO,
            due_date=now + timedelta(minutes=10),
        ),
        make_task(
            project.id,
            owner.id,
            "Due this week",
            status=TaskStatus.TODO,
            due_date=now + timedelta(days=2),
        ),
        make_task(
            project.id,
            owner.id,
            "Due later",
            status=TaskStatus.TODO,
            due_date=now + timedelta(days=10),
        ),
        make_task(
            project.id,
            owner.id,
            "No deadline",
            status=TaskStatus.TODO,
        ),
        make_task(
            project.id,
            owner.id,
            "Completed in the past",
            status=TaskStatus.DONE,
            due_date=now - timedelta(days=3),
        ),
    ]

    await save_tasks(db_session, tasks)

    response = await client.get(f"{BASE_URL}/{project.id}/analytics/deadlines")

    assert response.status_code == 200

    data = response.json()

    assert data == {
        "project_id": str(project.id),
        "overdue": 1,
        "due_today": 1,
        "due_this_week": 1,
        "due_later": 1,
        "no_deadline": 1,
        "completed": 1,
    }

@pytest.mark.status_codes(200)
@pytest.mark.asyncio
async def test_empty_project_analytics(
    client,
    project,
):
    endpoints = [
        "overview",
        "tasks",
        "members",
        "deadlines",
    ]

    for endpoint in endpoints:
        response = await client.get(f"{BASE_URL}/{project.id}/analytics/{endpoint}")

        assert response.status_code == 200

        if endpoint == "members":
            members = response.json()

            assert len(members) == 2

            for member in members:
                assert member["total_tasks"] == 0
                assert member["completed_tasks"] == 0
                assert member["in_progress_tasks"] == 0
                assert member["todo_tasks"] == 0
                assert member["overdue_tasks"] == 0

            continue

        data = response.json()

        assert data["project_id"] == str(project.id)

        if endpoint == "overview":
            assert data["total_tasks"] == 0
            assert data["completion_rate"] == 0.0

        elif endpoint == "tasks":
            assert data["total_tasks"] == 0
            assert data["statuses"] == {
                "todo": 0,
                "in_progress": 0,
                "done": 0,
            }
            assert data["priorities"] == {
                "low": 0,
                "medium": 0,
                "high": 0,
            }

        elif endpoint == "deadlines":
            assert data["overdue"] == 0
            assert data["due_today"] == 0
            assert data["due_this_week"] == 0
            assert data["due_later"] == 0
            assert data["no_deadline"] == 0
            assert data["completed"] == 0

@pytest.mark.status_codes(404)
@pytest.mark.asyncio
@pytest.mark.parametrize(
    "endpoint",
    [
        "overview",
        "tasks",
        "members",
        "deadlines",
    ],
)
async def test_analytics_access_denied(
    client,
    project,
    test_users,
    auth_user,
    endpoint,
):
    # Пользователь существует, но не состоит в проекте.
    auth_user["user"] = test_users["outsider"]

    response = await client.get(f"{BASE_URL}/{project.id}/analytics/{endpoint}")

    assert response.status_code == 404
    assert response.json()["detail"] == "Проект не найден"

@pytest.mark.status_codes(404)
@pytest.mark.asyncio
@pytest.mark.parametrize(
    "endpoint",
    [
        "overview",
        "tasks",
        "members",
        "deadlines",
    ],
)
async def test_analytics_project_not_found(
    client,
    endpoint,
):
    project_id = uuid.uuid4()

    response = await client.get(f"{BASE_URL}/{project_id}/analytics/{endpoint}")

    assert response.status_code == 404
    assert response.json()["detail"] == "Проект не найден"
