import pytest

@pytest.mark.status_codes(201)
@pytest.mark.asyncio
async def test_create_task(client, project):
    response = await client.post(
        f"/api/v1/projects/{project.id}/tasks",
        json={
            "title": "Test task",
            "description": "Test description",
            "priority": "HIGH",
        },
    )

    assert response.status_code == 201

    data = response.json()

    assert data["title"] == "Test task"
    assert data["status"] == "TODO"
    assert data["priority"] == "HIGH"
    assert data["project_id"] == str(project.id)
    assert data["assignee_id"] is None

@pytest.mark.status_codes(422)
@pytest.mark.asyncio
async def test_create_task_invalid_title(client, project):
    response = await client.post(
        f"/api/v1/projects/{project.id}/tasks",
        json={
            "title": "   ",
        },
    )

    assert response.status_code == 422

@pytest.mark.status_codes(422)
@pytest.mark.asyncio
async def test_create_task_invalid_priority(client, project):
    response = await client.post(
        f"/api/v1/projects/{project.id}/tasks",
        json={
            "title": "Task",
            "priority": "URGENT",
        },
    )

    assert response.status_code == 422

@pytest.mark.status_codes(201)
@pytest.mark.asyncio
async def test_create_task_with_assignee(
    client,
    project,
    test_users,
):
    member = test_users["member"]

    response = await client.post(
        f"/api/v1/projects/{project.id}/tasks",
        json={
            "title": "Assigned task",
            "assignee_id": str(member.id),
        },
    )

    assert response.status_code == 201

    data = response.json()

    assert data["assignee_id"] == str(member.id)

@pytest.mark.status_codes(400)
@pytest.mark.asyncio
async def test_assign_task_to_outsider(
    client,
    project,
    test_users,
):
    outsider = test_users["outsider"]

    response = await client.post(
        f"/api/v1/projects/{project.id}/tasks",
        json={
            "title": "Assigned task",
            "assignee_id": str(outsider.id),
        },
    )

    assert response.status_code == 400

@pytest.mark.status_codes(200)
@pytest.mark.asyncio
async def test_read_project_tasks(client, project):
    await client.post(
        f"/api/v1/projects/{project.id}/tasks",
        json={"title": "Task 1"},
    )

    await client.post(
        f"/api/v1/projects/{project.id}/tasks",
        json={"title": "Task 2"},
    )

    response = await client.get(f"/api/v1/projects/{project.id}/tasks")

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 2
    assert len(data["items"]) == 2

@pytest.mark.status_codes(200)
@pytest.mark.asyncio
async def test_filter_tasks_by_status(client, project):
    await client.post(
        f"/api/v1/projects/{project.id}/tasks",
        json={"title": "Task 1"},
    )

    response = await client.get(f"/api/v1/projects/{project.id}/tasks?status=TODO")

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 1
    assert data["items"][0]["status"] == "TODO"

@pytest.mark.status_codes(200)
@pytest.mark.asyncio
async def test_tasks_pagination(client, project):
    for i in range(3):
        await client.post(
            f"/api/v1/projects/{project.id}/tasks",
            json={"title": f"Task {i}"},
        )

    response = await client.get(f"/api/v1/projects/{project.id}/tasks?page=1&per_page=2")

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 3
    assert len(data["items"]) == 2
    assert data["pages"] == 2

@pytest.mark.status_codes(200)
@pytest.mark.asyncio
async def test_sort_tasks_by_priority(client, project):
    priorities = ["LOW", "HIGH", "MEDIUM"]

    for priority in priorities:
        await client.post(
            f"/api/v1/projects/{project.id}/tasks",
            json={
                "title": priority,
                "priority": priority,
            },
        )

    response = await client.get(f"/api/v1/projects/{project.id}/tasks?sort_by=priority&order=asc")

    assert response.status_code == 200

    data = response.json()

    result_priorities = [task["priority"] for task in data["items"]]

    assert result_priorities == ["LOW", "MEDIUM", "HIGH"]

@pytest.mark.status_codes(200)
@pytest.mark.asyncio
async def test_update_task_status(client, project):
    create_response = await client.post(
        f"/api/v1/projects/{project.id}/tasks",
        json={"title": "Task"},
    )

    task_id = create_response.json()["id"]

    response = await client.patch(
        f"/api/v1/projects/{project.id}/tasks/{task_id}",
        json={
            "status": "IN_PROGRESS",
        },
    )

    assert response.status_code == 200

    assert response.json()["status"] == "IN_PROGRESS"

@pytest.mark.status_codes(422)
@pytest.mark.asyncio
async def test_update_task_empty_patch(client, project):
    create_response = await client.post(
        f"/api/v1/projects/{project.id}/tasks",
        json={"title": "Task"},
    )

    task_id = create_response.json()["id"]

    response = await client.patch(
        f"/api/v1/projects/{project.id}/tasks/{task_id}",
        json={},
    )

    assert response.status_code == 422

@pytest.mark.status_codes(422)
@pytest.mark.asyncio
async def test_update_task_null_title(client, project):
    create_response = await client.post(
        f"/api/v1/projects/{project.id}/tasks",
        json={"title": "Task"},
    )

    task_id = create_response.json()["id"]

    response = await client.patch(
        f"/api/v1/projects/{project.id}/tasks/{task_id}",
        json={
            "title": None,
        },
    )

    assert response.status_code == 422

@pytest.mark.status_codes(200)
@pytest.mark.asyncio
async def test_member_can_update_task_status(
    client,
    project,
    auth_user,
    test_users,
):
    create_response = await client.post(
        f"/api/v1/projects/{project.id}/tasks",
        json={"title": "Task"},
    )

    task_id = create_response.json()["id"]

    auth_user["user"] = test_users["member"]

    response = await client.patch(
        f"/api/v1/projects/{project.id}/tasks/{task_id}",
        json={
            "status": "IN_PROGRESS",
        },
    )

    assert response.status_code == 200
    assert response.json()["status"] == "IN_PROGRESS"

@pytest.mark.status_codes(403)
@pytest.mark.asyncio
async def test_member_cannot_change_task_title(
    client,
    project,
    auth_user,
    test_users,
):
    create_response = await client.post(
        f"/api/v1/projects/{project.id}/tasks",
        json={"title": "Task"},
    )

    task_id = create_response.json()["id"]

    auth_user["user"] = test_users["member"]

    response = await client.patch(
        f"/api/v1/projects/{project.id}/tasks/{task_id}",
        json={
            "title": "New title",
        },
    )

    assert response.status_code == 403

@pytest.mark.status_codes(200)
@pytest.mark.asyncio
async def test_read_my_tasks(
    client,
    project,
    test_users,
):
    member = test_users["member"]

    await client.post(
        f"/api/v1/projects/{project.id}/tasks",
        json={
            "title": "Assigned task",
            "assignee_id": str(member.id),
        },
    )

    response = await client.get("/api/v1/tasks/my")

    assert response.status_code == 200

    data = response.json()

    # Авторизован владелец, а не исполнитель.
    assert data["total"] == 0

@pytest.mark.status_codes(200)
@pytest.mark.asyncio
async def test_member_read_my_tasks(
    client,
    project,
    test_users,
    auth_user,
):
    member = test_users["member"]

    await client.post(
        f"/api/v1/projects/{project.id}/tasks",
        json={
            "title": "Assigned task",
            "assignee_id": str(member.id),
        },
    )

    auth_user["user"] = member

    response = await client.get("/api/v1/tasks/my")

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 1
    assert data["items"][0]["title"] == "Assigned task"

@pytest.mark.status_codes(204, 404)
@pytest.mark.asyncio
async def test_delete_task(client, project):
    create_response = await client.post(
        f"/api/v1/projects/{project.id}/tasks",
        json={"title": "Task"},
    )

    task_id = create_response.json()["id"]

    response = await client.delete(f"/api/v1/projects/{project.id}/tasks/{task_id}")

    assert response.status_code == 204

    read_response = await client.get(f"/api/v1/projects/{project.id}/tasks/{task_id}")

    assert read_response.status_code == 404
