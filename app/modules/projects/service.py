import math
import uuid

from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.modules.projects.models import Project, ProjectMember, ProjectRole
from app.modules.projects.schemas import ProjectCreate, ProjectUpdate
from app.modules.users.models import User


async def create_project(
    db: AsyncSession,
    user: User,
    data: ProjectCreate,
) -> Project:
    project = Project(
        name=data.name,
        description=data.description,
        owner_id=user.id,
    )

    db.add(project)
    await db.flush()

    membership = ProjectMember(
        project_id=project.id,
        user_id=user.id,
        role=ProjectRole.OWNER,
    )

    db.add(membership)

    await db.commit()
    await db.refresh(project)

    return project


async def get_user_projects(
    db: AsyncSession,
    user_id: uuid.UUID,
    page: int,
    per_page: int,
    sort_by: str = "created_at",
    order: str = "desc",
):
    filters = [
        ProjectMember.user_id == user_id,
    ]

    count_query = (
        select(func.count())
        .select_from(Project)
        .join(ProjectMember, Project.id == ProjectMember.project_id)
        .where(*filters)
    )

    total = await db.scalar(count_query) or 0

    sort_expression = getattr(Project, sort_by)

    if order == "asc":
        sort_expression = sort_expression.asc()
    else:
        sort_expression = sort_expression.desc()

    query = (
        select(Project)
        .join(ProjectMember, Project.id == ProjectMember.project_id)
        .where(*filters)
        .order_by(sort_expression, Project.id.asc())
        .limit(per_page)
        .offset((page - 1) * per_page)
    )

    result = await db.execute(query)
    items = list(result.scalars().all())

    return {
        "items": items,
        "total": total,
        "page": page,
        "per_page": per_page,
        "pages": math.ceil(total / per_page) if total else 0,
    }


def get_member_sort_expression(sort_by: str):
    if sort_by == "role":
        return case(
            (ProjectMember.role == ProjectRole.OWNER, 1),
            (ProjectMember.role == ProjectRole.MEMBER, 2),
        )

    return ProjectMember.joined_at


async def get_project(
    db: AsyncSession,
    project_id: uuid.UUID,
    user_id: uuid.UUID,
) -> Project | None:
    stmt = (
        select(Project)
        .join(ProjectMember, ProjectMember.project_id == Project.id)
        .where(
            Project.id == project_id,
            ProjectMember.user_id == user_id,
        )
    )

    return await db.scalar(stmt)


async def update_project(
    db: AsyncSession,
    project: Project,
    data: ProjectUpdate,
) -> Project:
    update_data = data.model_dump(exclude_unset=True)

    for field, value in update_data.items():
        setattr(project, field, value)

    await db.commit()
    await db.refresh(project)

    return project


async def delete_project(
    db: AsyncSession,
    project: Project,
) -> None:
    await db.delete(project)
    await db.commit()


async def get_project_members(
    db: AsyncSession,
    project_id: uuid.UUID,
    page: int,
    per_page: int,
    role: ProjectRole | None = None,
    sort_by: str = "joined_at",
    order: str = "asc",
):
    filters = [
        ProjectMember.project_id == project_id,
    ]

    if role is not None:
        filters.append(ProjectMember.role == role)

    count_query = select(func.count()).select_from(ProjectMember).where(*filters)

    total = await db.scalar(count_query) or 0

    sort_expression = get_member_sort_expression(sort_by)

    if order == "asc":
        sort_expression = sort_expression.asc()
    else:
        sort_expression = sort_expression.desc()

    query = (
        select(ProjectMember)
        .options(selectinload(ProjectMember.user))
        .where(*filters)
        .order_by(sort_expression, ProjectMember.id.asc())
        .limit(per_page)
        .offset((page - 1) * per_page)
    )

    result = await db.execute(query)
    items = list(result.scalars().all())

    return {
        "items": items,
        "total": total,
        "page": page,
        "per_page": per_page,
        "pages": math.ceil(total / per_page) if total else 0,
    }


async def get_project_member(
    db: AsyncSession,
    project_id: uuid.UUID,
    user_id: uuid.UUID,
) -> ProjectMember | None:
    stmt = (
        select(ProjectMember)
        .options(selectinload(ProjectMember.user))
        .where(
            ProjectMember.project_id == project_id,
            ProjectMember.user_id == user_id,
        )
    )

    return await db.scalar(stmt)


async def add_project_member(
    db: AsyncSession,
    project_id: uuid.UUID,
    user_id: uuid.UUID,
) -> ProjectMember | None:
    user = await db.get(User, user_id)

    if user is None:
        raise ValueError("Пользователь не найден")

    existing_member = await get_project_member(
        db,
        project_id,
        user_id,
    )

    if existing_member is not None:
        raise ValueError("Пользователь уже состоит в проекте")

    membership = ProjectMember(
        project_id=project_id,
        user_id=user_id,
        role=ProjectRole.MEMBER,
    )

    db.add(membership)
    await db.commit()

    return await get_project_member(
        db,
        project_id,
        user_id,
    )


async def remove_project_member(
    db: AsyncSession,
    membership: ProjectMember,
) -> None:
    await db.delete(membership)
    await db.commit()
