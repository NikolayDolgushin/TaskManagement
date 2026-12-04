import uuid

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.api.deps import get_current_user
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.modules.projects.models import Project, ProjectMember
from app.modules.users.models import GlobalRole, User

DATABASE_URL = "sqlite+aiosqlite:///:memory:"

engine = create_async_engine(DATABASE_URL)

TestingSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


@pytest.fixture(scope="session", autouse=True)
async def setup_database():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    yield

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)

    await engine.dispose()


@pytest.fixture
async def db_session():
    async with engine.begin() as conn:
        for table in reversed(Base.metadata.sorted_tables):
            await conn.execute(table.delete())

    async with TestingSessionLocal() as session:
        yield session


@pytest.fixture
async def test_users(db_session):
    owner = User(
        id=uuid.uuid4(),
        first_name="Owner",
        last_name="Test",
        email="owner@test.com",
        password_hash="hashed",
        role=GlobalRole.USER,
    )

    member = User(
        id=uuid.uuid4(),
        first_name="Member",
        last_name="Test",
        email="member@test.com",
        password_hash="hashed",
        role=GlobalRole.USER,
    )

    outsider = User(
        id=uuid.uuid4(),
        first_name="Outsider",
        last_name="Test",
        email="outsider@test.com",
        password_hash="hashed",
        role=GlobalRole.USER,
    )
    admin = User(
        id=uuid.uuid4(),
        first_name="Admin",
        last_name="Test",
        email="admin@test.com",
        password_hash="hashed",
        role=GlobalRole.ADMIN,
    )

    db_session.add_all([owner, member, outsider, admin])
    await db_session.commit()

    return {
        "owner": owner,
        "member": member,
        "outsider": outsider,
        "admin": admin,
    }


@pytest.fixture
async def project(db_session, test_users):
    owner = test_users["owner"]
    member = test_users["member"]

    project = Project(
        name="Test Project",
        description="Project for testing",
        owner_id=owner.id,
    )

    db_session.add(project)
    await db_session.flush()

    owner_membership = ProjectMember(
        project_id=project.id,
        user_id=owner.id,
        role="OWNER",
    )

    member_membership = ProjectMember(
        project_id=project.id,
        user_id=member.id,
        role="MEMBER",
    )

    db_session.add_all([owner_membership, member_membership])
    await db_session.commit()

    return project


@pytest.fixture
async def auth_user(test_users):
    return {"user": test_users["owner"]}


@pytest.fixture
async def client(auth_user):
    async def override_get_db():
        async with TestingSessionLocal() as session:
            yield session

    async def override_get_current_user():
        return auth_user["user"]

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = override_get_current_user

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as test_client:
        yield test_client

    app.dependency_overrides.clear()


@pytest.fixture
async def admin_client(client, auth_user, test_users):
    auth_user["user"] = test_users["admin"]
    return client


@pytest.fixture
async def auth_client():
    # Очищаем базу перед каждым тестом авторизации.
    async with engine.begin() as conn:
        for table in reversed(Base.metadata.sorted_tables):
            await conn.execute(table.delete())

    async def override_get_db():
        async with TestingSessionLocal() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides.pop(get_current_user, None)

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as test_client:
        yield test_client

    app.dependency_overrides.clear()

@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()

    if report.when != "call":
        return

    marker = item.get_closest_marker("status_codes")

    if marker is None:
        return

    codes = "-".join(str(code) for code in marker.args)
    report.nodeid = f"{report.nodeid}[HTTP-{codes}]"