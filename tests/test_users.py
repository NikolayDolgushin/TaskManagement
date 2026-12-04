
import pytest


@pytest.mark.status_codes(201, 200)
@pytest.mark.asyncio
async def test_register_user(auth_client):
    response = await auth_client.post(
        "/api/v1/auth/register",
        json={
            "email": "newuser@test.com",
            "password": "password123",
            "first_name": "New",
            "last_name": "User",
        },
    )

    assert response.status_code == 201

    data = response.json()

    assert data["access_token"]
    assert data["token_type"] == "bearer"

    # Проверяем, что выданный токен действительно работает.
    profile_response = await auth_client.get(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {data['access_token']}"},
    )

    assert profile_response.status_code == 200

    profile = profile_response.json()

    assert profile["email"] == "newuser@test.com"
    assert profile["first_name"] == "New"
    assert profile["last_name"] == "User"


@pytest.mark.status_codes(201, 409)
@pytest.mark.asyncio
async def test_register_duplicate_email(auth_client):
    payload = {
        "email": "duplicate@test.com",
        "password": "password123",
        "first_name": "First",
        "last_name": "User",
    }

    first_response = await auth_client.post(
        "/api/v1/auth/register",
        json=payload,
    )

    second_response = await auth_client.post(
        "/api/v1/auth/register",
        json=payload,
    )

    assert first_response.status_code == 201
    assert second_response.status_code == 409


@pytest.mark.status_codes(201, 200)
@pytest.mark.asyncio
async def test_register_email_is_normalized(auth_client):
    response = await auth_client.post(
        "/api/v1/auth/register",
        json={
            "email": "NewUser@TEST.COM",
            "password": "password123",
            "first_name": "New",
            "last_name": "User",
        },
    )

    assert response.status_code == 201

    token = response.json()["access_token"]

    profile_response = await auth_client.get(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert profile_response.status_code == 200
    assert profile_response.json()["email"] == "newuser@test.com"


@pytest.mark.status_codes(422)
@pytest.mark.asyncio
async def test_register_invalid_email(auth_client):
    response = await auth_client.post(
        "/api/v1/auth/register",
        json={
            "email": "not-an-email",
            "password": "password123",
            "first_name": "New",
            "last_name": "User",
        },
    )

    assert response.status_code == 422


@pytest.mark.status_codes(422)
@pytest.mark.asyncio
async def test_register_short_password(auth_client):
    response = await auth_client.post(
        "/api/v1/auth/register",
        json={
            "email": "short@test.com",
            "password": "123",
            "first_name": "New",
            "last_name": "User",
        },
    )

    assert response.status_code == 422


@pytest.mark.status_codes(200, 200)
@pytest.mark.asyncio
async def test_login_user(auth_client):
    await auth_client.post(
        "/api/v1/auth/register",
        json={
            "email": "login@test.com",
            "password": "password123",
            "first_name": "Login",
            "last_name": "User",
        },
    )

    response = await auth_client.post(
        "/api/v1/auth/login",
        json={
            "email": "login@test.com",
            "password": "password123",
        },
    )

    assert response.status_code == 200

    data = response.json()

    assert data["access_token"]
    assert data["token_type"] == "bearer"

    profile_response = await auth_client.get(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {data['access_token']}"},
    )

    assert profile_response.status_code == 200
    assert profile_response.json()["email"] == "login@test.com"


@pytest.mark.status_codes(401)
@pytest.mark.asyncio
async def test_login_with_wrong_password(auth_client):
    await auth_client.post(
        "/api/v1/auth/register",
        json={
            "email": "wrongpass@test.com",
            "password": "password123",
            "first_name": "Wrong",
            "last_name": "Password",
        },
    )

    response = await auth_client.post(
        "/api/v1/auth/login",
        json={
            "email": "wrongpass@test.com",
            "password": "wrongpassword",
        },
    )

    assert response.status_code == 401


@pytest.mark.status_codes(401)
@pytest.mark.asyncio
async def test_login_nonexistent_user(auth_client):
    response = await auth_client.post(
        "/api/v1/auth/login",
        json={
            "email": "unknown@test.com",
            "password": "password123",
        },
    )

    assert response.status_code == 401


@pytest.mark.status_codes(204, 401)
@pytest.mark.asyncio
async def test_login_inactive_user(auth_client):
    registration_response = await auth_client.post(
        "/api/v1/auth/register",
        json={
            "email": "inactive@test.com",
            "password": "password123",
            "first_name": "Inactive",
            "last_name": "User",
        },
    )

    token = registration_response.json()["access_token"]

    # Деактивируем аккаунт через существующий endpoint.
    deactivation_response = await auth_client.delete(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {token}"},
    )

    assert deactivation_response.status_code == 204

    login_response = await auth_client.post(
        "/api/v1/auth/login",
        json={
            "email": "inactive@test.com",
            "password": "password123",
        },
    )

    assert login_response.status_code == 401


@pytest.mark.status_codes(200)
@pytest.mark.asyncio
async def test_login_email_is_case_insensitive(auth_client):
    await auth_client.post(
        "/api/v1/auth/register",
        json={
            "email": "case@test.com",
            "password": "password123",
            "first_name": "Case",
            "last_name": "User",
        },
    )

    response = await auth_client.post(
        "/api/v1/auth/login",
        json={
            "email": "CASE@TEST.COM",
            "password": "password123",
        },
    )

    assert response.status_code == 200
    assert response.json()["access_token"]
