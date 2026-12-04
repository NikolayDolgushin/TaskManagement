import math
import uuid
from datetime import datetime

from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.projects.models import Project, ProjectMember
from app.modules.tasks.models import Task, TaskPriority, TaskStatus
from app.modules.tasks.schemas import TaskCreate, TaskUpdate


async def get_project_member(
    db: AsyncSession,
    project_id: uuid.UUID,
    user_id: uuid.UUID,
) -> ProjectMember | None:
    result = await db.execute(
        select(ProjectMember).where(
            ProjectMember.project_id == project_id,
            ProjectMember.user_id == user_id,
        )
    )
    return result.scalar_one_or_none()


async def get_project(
    db: AsyncSession,
    project_id: uuid.UUID,
) -> Project | None:
    return await db.get(Project, project_id)


async def get_task(
    db: AsyncSession,
    project_id: uuid.UUID,
    task_id: uuid.UUID,
) -> Task | None:
    result = await db.execute(
        select(Task).where(
            Task.id == task_id,
            Task.project_id == project_id,
        )
    )
    return result.scalar_one_or_none()


async def validate_assignee(
    db: AsyncSession,
    project_id: uuid.UUID,
    assignee_id: uuid.UUID | None,
) -> bool:
    if assignee_id is None:
        return True

    membership = await get_project_member(
        db,
        project_id,
        assignee_id,
    )
    return membership is not None


async def create_task(
    db: AsyncSession,
    project_id: uuid.UUID,
    creator_id: uuid.UUID,
    data: TaskCreate,
) -> Task:
    task = Task(
        project_id=project_id,
        creator_id=creator_id,
        assignee_id=data.assignee_id,
        title=data.title,
        description=data.description,
        priority=data.priority,
        due_date=data.due_date,
    )

    db.add(task)
    await db.commit()
    await db.refresh(task)

    return task


async def get_project_tasks(
    db: AsyncSession,
    project_id: uuid.UUID,
    page: int,
    per_page: int,
    status: TaskStatus | None = None,
    priority: TaskPriority | None = None,
    assignee_id: uuid.UUID | None = None,
    due_before: datetime | None = None,
    due_after: datetime | None = None,
    sort_by: str = "created_at",
    order: str = "desc",
):
    filters = [Task.project_id == project_id]

    if status is not None:
        filters.append(Task.status == status)

    if priority is not None:
        filters.append(Task.priority == priority)

    if assignee_id is not None:
        filters.append(Task.assignee_id == assignee_id)

    if due_before is not None:
        filters.append(Task.due_date <= due_before)

    if due_after is not None:
        filters.append(Task.due_date >= due_after)

    count_query = select(func.count()).select_from(Task).where(*filters)

    total = await db.scalar(count_query) or 0

    sort_expression = get_task_sort_expression(sort_by)

    if order == "asc":
        sort_expression = sort_expression.asc()
    else:
        sort_expression = sort_expression.desc()

    query = (
        select(Task)
        .where(*filters)
        .order_by(
            sort_expression,
            Task.id.asc(),
        )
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


def get_task_sort_expression(sort_by: str):
    if sort_by == "priority":
        return case(
            (Task.priority == TaskPriority.LOW, 1),
            (Task.priority == TaskPriority.MEDIUM, 2),
            (Task.priority == TaskPriority.HIGH, 3),
        )

    if sort_by == "status":
        return case(
            (Task.status == TaskStatus.TODO, 1),
            (Task.status == TaskStatus.IN_PROGRESS, 2),
            (Task.status == TaskStatus.DONE, 3),
        )

    return getattr(Task, sort_by)


async def get_my_tasks(
    db: AsyncSession,
    user_id: uuid.UUID,
    page: int,
    per_page: int,
    status: TaskStatus | None = None,
    priority: TaskPriority | None = None,
    project_id: uuid.UUID | None = None,
    due_before: datetime | None = None,
    due_after: datetime | None = None,
    sort_by: str = "due_date",
    order: str = "asc",
):
    filters = [Task.assignee_id == user_id]

    if status is not None:
        filters.append(Task.status == status)

    if priority is not None:
        filters.append(Task.priority == priority)

    if project_id is not None:
        filters.append(Task.project_id == project_id)

    if due_before is not None:
        filters.append(Task.due_date <= due_before)

    if due_after is not None:
        filters.append(Task.due_date >= due_after)

    count_query = select(func.count()).select_from(Task).where(*filters)

    total = await db.scalar(count_query) or 0

    sort_expression = get_task_sort_expression(sort_by)

    if order == "asc":
        sort_expression = sort_expression.asc()
    else:
        sort_expression = sort_expression.desc()

    query = (
        select(Task)
        .where(*filters)
        .order_by(
            sort_expression.nullslast(),
            Task.id.asc(),
        )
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


async def update_task(
    db: AsyncSession,
    task: Task,
    data: TaskUpdate,
) -> Task:
    update_data = data.model_dump(exclude_unset=True)

    for field, value in update_data.items():
        setattr(task, field, value)

    await db.commit()
    await db.refresh(task)

    return task


async def delete_task(
    db: AsyncSession,
    task: Task,
) -> None:
    await db.delete(task)
    await db.commit()
