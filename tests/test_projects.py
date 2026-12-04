import pytest

@pytest.mark.status_codes(200)
@pytest.mark.asyncio
async def test_read_projects(client, project):
    response = await client.get("/api/v1/projects/")

    assert response.status_code == 200

    data = response.json()

    assert "items" in data
    assert data["total"] == 1
    assert data["page"] == 1
    assert data["per_page"] == 20
    assert len(data["items"]) == 1

@pytest.mark.status_codes(200)
@pytest.mark.asyncio
async def test_projects_pagination(client, project):
    response = await client.get("/api/v1/projects/?page=1&per_page=1")

    assert response.status_code == 200

    data = response.json()

    assert data["page"] == 1
    assert data["per_page"] == 1

@pytest.mark.status_codes(200)
@pytest.mark.asyncio
async def test_read_project_members(client, project):
    response = await client.get(f"/api/v1/projects/{project.id}/members")

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 2
    assert len(data["items"]) == 2

@pytest.mark.status_codes(200)
@pytest.mark.asyncio
async def test_filter_project_members_by_role(client, project):
    response = await client.get(f"/api/v1/projects/{project.id}/members?role=OWNER")

    assert response.status_code == 200

    data = response.json()

    assert data["total"] == 1
    assert data["items"][0]["role"] == "OWNER"

@pytest.mark.status_codes(404)
@pytest.mark.asyncio
async def test_project_not_accessible_to_outsider(
    client,
    project,
    auth_user,
    test_users,
):
    auth_user["user"] = test_users["outsider"]

    response = await client.get(f"/api/v1/projects/{project.id}")

    assert response.status_code == 404
