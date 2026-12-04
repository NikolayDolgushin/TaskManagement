import uuid
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.common.pagination import PaginatedResponse
from app.db.session import get_db
from app.modules.projects.models import ProjectRole
from app.modules.tasks import service
from app.modules.tasks.models import TaskPriority, TaskStatus
from app.modules.tasks.schemas import TaskCreate, TaskRead, TaskUpdate
from app.modules.users.models import User

router = APIRouter(tags=["Tasks"])


@router.post(
    "/projects/{project_id}/tasks",
    response_model=TaskRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_project_task(
    project_id: uuid.UUID,
    data: TaskCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    membership = await service.get_project_member(
        db,
        project_id,
        current_user.id,
    )

    if membership is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Проект не найден",
        )

    if data.assignee_id is not None:
        is_valid_assignee = await service.validate_assignee(
            db,
            project_id,
            data.assignee_id,
        )

        if not is_valid_assignee:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Исполнитель не является участником проекта",
            )

    return await service.create_task(
        db,
        project_id,
        current_user.id,
        data,
    )


@router.get(
    "/projects/{project_id}/tasks",
    response_model=PaginatedResponse[TaskRead],
)
async def read_project_tasks(
    project_id: uuid.UUID,
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    status_filter: TaskStatus | None = Query(
        default=None,
        alias="status",
    ),
    priority: TaskPriority | None = Query(default=None),
    assignee_id: uuid.UUID | None = Query(default=None),
    due_before: datetime | None = Query(default=None),
    due_after: datetime | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    sort_by: Literal[
        "created_at",
        "due_date",
        "priority",
        "title",
        "status",
    ] = Query(default="created_at"),
    order: Literal["asc", "desc"] = Query(default="desc"),
):
    membership = await service.get_project_member(
        db,
        project_id,
        current_user.id,
    )

    if membership is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Проект не найден",
        )

    if due_before is not None and due_after is not None and due_after > due_before:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="due_after не может быть больше due_before",
        )

    return await service.get_project_tasks(
        db=db,
        project_id=project_id,
        page=page,
        per_page=per_page,
        status=status_filter,
        priority=priority,
        assignee_id=assignee_id,
        due_before=due_before,
        due_after=due_after,
        sort_by=sort_by,
        order=order,
    )


@router.get(
    "/projects/{project_id}/tasks/{task_id}",
    response_model=TaskRead,
)
async def read_project_task(
    project_id: uuid.UUID,
    task_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    membership = await service.get_project_member(
        db,
        project_id,
        current_user.id,
    )

    if membership is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Проект не найден",
        )

    task = await service.get_task(db, project_id, task_id)

    if task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Задача не найдена",
        )

    return task


@router.patch(
    "/projects/{project_id}/tasks/{task_id}",
    response_model=TaskRead,
)
async def update_project_task(
    project_id: uuid.UUID,
    task_id: uuid.UUID,
    data: TaskUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    membership = await service.get_project_member(
        db,
        project_id,
        current_user.id,
    )

    if membership is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Проект не найден",
        )

    task = await service.get_task(db, project_id, task_id)

    if task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Задача не найдена",
        )

    update_data = data.model_dump(exclude_unset=True)

    # Все участники могут изменять только статус задачи.
    is_status_only_update = bool(update_data) and set(update_data.keys()) == {"status"}

    is_owner = membership.role == ProjectRole.OWNER
    is_creator = task.creator_id == current_user.id

    # Полное редактирование доступно создателю и владельцу.
    if not is_status_only_update and not (is_owner or is_creator):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Недостаточно прав для изменения задачи",
        )

    # Если исполнитель передан в PATCH, проверяем его членство.
    if "assignee_id" in update_data:
        is_valid_assignee = await service.validate_assignee(
            db,
            project_id,
            update_data["assignee_id"],
        )

        if not is_valid_assignee:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Исполнитель не является участником проекта",
            )

    return await service.update_task(db, task, data)


@router.delete(
    "/projects/{project_id}/tasks/{task_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
async def delete_project_task(
    project_id: uuid.UUID,
    task_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    membership = await service.get_project_member(
        db,
        project_id,
        current_user.id,
    )

    if membership is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Проект не найден",
        )

    task = await service.get_task(db, project_id, task_id)

    if task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Задача не найдена",
        )

    is_owner = membership.role == ProjectRole.OWNER
    is_creator = task.creator_id == current_user.id

    if not (is_owner or is_creator):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Недостаточно прав для удаления задачи",
        )

    await service.delete_task(db, task)


@router.get(
    "/tasks/my",
    response_model=PaginatedResponse[TaskRead],
)
async def read_my_tasks(
    page: int = Query(1, ge=1),
    per_page: int = Query(20, ge=1, le=100),
    status_filter: TaskStatus | None = Query(
        default=None,
        alias="status",
    ),
    priority: TaskPriority | None = Query(default=None),
    project_id: uuid.UUID | None = Query(default=None),
    due_before: datetime | None = Query(default=None),
    due_after: datetime | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
    sort_by: Literal[
        "created_at",
        "due_date",
        "priority",
        "title",
        "status",
    ] = Query(default="due_date"),
    order: Literal["asc", "desc"] = Query(default="asc"),
):
    if due_before is not None and due_after is not None and due_after > due_before:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="due_after не может быть больше due_before",
        )

    return await service.get_my_tasks(
        db=db,
        user_id=current_user.id,
        page=page,
        per_page=per_page,
        status=status_filter,
        priority=priority,
        project_id=project_id,
        due_before=due_before,
        due_after=due_after,
        sort_by=sort_by,
        order=order,
    )
