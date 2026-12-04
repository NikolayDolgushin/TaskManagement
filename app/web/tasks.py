from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Form, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.session import get_db
from app.modules.projects.models import ProjectRole
from app.modules.projects.service import get_project, get_project_members
from app.modules.tasks import service as task_service
from app.modules.tasks.models import Task, TaskPriority, TaskStatus
from app.modules.tasks.schemas import TaskCreate, TaskUpdate
from app.modules.tasks.service import create_task, validate_assignee
from app.modules.users.models import User
from app.web.deps import get_current_web_user
from app.web.router import templates

router = APIRouter(tags=["web"])


@router.post(
    "/projects/{project_id}/tasks/create",
    include_in_schema=False,
)
async def create_task_web(
    project_id: UUID,
    title: str = Form(...),
    description: str = Form(""),
    priority: TaskPriority = Form(TaskPriority.MEDIUM),
    assignee_id: str = Form(""),
    due_date: str = Form(""),
    db: AsyncSession = Depends(get_db),
    current_user: User | None = Depends(get_current_web_user),
):
    if current_user is None:
        return RedirectResponse(
            "/auth/login",
            status_code=status.HTTP_303_SEE_OTHER,
        )

    project = await get_project(
        db=db,
        project_id=project_id,
        user_id=current_user.id,
    )

    if project is None:
        return RedirectResponse(
            "/projects/",
            status_code=status.HTTP_303_SEE_OTHER,
        )

    parsed_assignee_id = UUID(assignee_id) if assignee_id else None

    if parsed_assignee_id is not None:
        is_valid_assignee = await validate_assignee(
            db=db,
            project_id=project_id,
            assignee_id=parsed_assignee_id,
        )

        if not is_valid_assignee:
            return RedirectResponse(
                f"/projects/{project_id}?task_error=invalid_assignee",
                status_code=status.HTTP_303_SEE_OTHER,
            )

    parsed_due_date = None

    if due_date:
        parsed_due_date = datetime.fromisoformat(due_date)

        if parsed_due_date.tzinfo is None:
            parsed_due_date = parsed_due_date.replace(tzinfo=UTC)

    task_data = TaskCreate(
        title=title,
        description=description.strip() or None,
        assignee_id=parsed_assignee_id,
        priority=priority,
        due_date=parsed_due_date,
    )

    await create_task(
        db=db,
        project_id=project_id,
        creator_id=current_user.id,
        data=task_data,
    )

    return RedirectResponse(
        f"/projects/{project_id}",
        status_code=status.HTTP_303_SEE_OTHER,
    )


@router.get(
    "/projects/{project_id}/tasks/{task_id}",
    response_class=HTMLResponse,
    include_in_schema=False,
)
async def task_detail_page(
    request: Request,
    project_id: UUID,
    task_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User | None = Depends(get_current_web_user),
):
    if current_user is None:
        return RedirectResponse(
            "/auth/login",
            status_code=status.HTTP_303_SEE_OTHER,
        )

    project = await get_project(
        db=db,
        project_id=project_id,
        user_id=current_user.id,
    )

    if project is None:
        return HTMLResponse("Проект не найден", status_code=404)

    membership = await task_service.get_project_member(
        db,
        project_id,
        current_user.id,
    )

    task = await task_service.get_task(
        db,
        project_id,
        task_id,
    )

    if task is None:
        return HTMLResponse("Задача не найдена", status_code=404)

    # Загружаем связанные объекты для шаблона.
    result = await db.execute(
        select(Task)
        .options(
            selectinload(Task.creator),
            selectinload(Task.assignee),
        )
        .where(
            Task.id == task_id,
            Task.project_id == project_id,
        )
    )
    task = result.scalar_one()

    is_owner = membership.role == ProjectRole.OWNER
    is_creator = task.creator_id == current_user.id

    members_result = await get_project_members(
        db=db,
        project_id=project_id,
        page=1,
        per_page=100,
        sort_by="role",
        order="asc",
    )
    members = members_result["items"]

    return templates.TemplateResponse(
        request=request,
        name="tasks/detail.html",
        context={
            "current_user": current_user,
            "project": project,
            "task": task,
            "membership": membership,
            "members": members,
            "can_edit": is_owner or is_creator,
            "can_delete": is_owner or is_creator,
            "now": datetime.now(UTC),
            "statuses": list(TaskStatus),
        },
    )


@router.post(
    "/projects/{project_id}/tasks/{task_id}/edit",
    include_in_schema=False,
)
async def edit_task_page(
    project_id: UUID,
    task_id: UUID,
    title: str = Form(...),
    description: str = Form(""),
    priority: str = Form("MEDIUM"),
    assignee_id: str = Form(""),
    due_date: str = Form(""),
    db: AsyncSession = Depends(get_db),
    current_user: User | None = Depends(get_current_web_user),
):
    if current_user is None:
        return RedirectResponse(
            "/auth/login",
            status_code=status.HTTP_303_SEE_OTHER,
        )

    project = await get_project(db, project_id, current_user.id)
    if project is None:
        return HTMLResponse("Проект не найден", status_code=404)

    membership = await task_service.get_project_member(db, project_id, current_user.id)
    task = await task_service.get_task(db, project_id, task_id)

    if task is None:
        return HTMLResponse("Задача не найдена", status_code=404)

    if not (membership.role == ProjectRole.OWNER or task.creator_id == current_user.id):
        return HTMLResponse("Недостаточно прав", status_code=403)

    try:
        parsed_assignee_id = UUID(assignee_id) if assignee_id else None
        parsed_due_date = datetime.fromisoformat(due_date).replace(tzinfo=UTC) if due_date else None

        task_data = TaskUpdate(
            title=title,
            description=description.strip() or None,
            priority=priority,
            assignee_id=parsed_assignee_id,
            due_date=parsed_due_date,
        )
    except (ValueError, ValidationError):
        return RedirectResponse(
            f"/projects/{project_id}/tasks/{task_id}?error=invalid_task",
            status_code=status.HTTP_303_SEE_OTHER,
        )

    if not await task_service.validate_assignee(db, project_id, task_data.assignee_id):
        return RedirectResponse(
            f"/projects/{project_id}/tasks/{task_id}?error=invalid_assignee",
            status_code=status.HTTP_303_SEE_OTHER,
        )

    await task_service.update_task(db, task, task_data)

    return RedirectResponse(
        f"/projects/{project_id}/tasks/{task_id}",
        status_code=status.HTTP_303_SEE_OTHER,
    )


@router.post(
    "/projects/{project_id}/tasks/{task_id}/status",
    include_in_schema=False,
)
async def change_task_status_page(
    project_id: UUID,
    task_id: UUID,
    new_status: str = Form(...),
    db: AsyncSession = Depends(get_db),
    current_user: User | None = Depends(get_current_web_user),
):
    if current_user is None:
        return RedirectResponse(
            "/auth/login",
            status_code=status.HTTP_303_SEE_OTHER,
        )

    project = await get_project(db, project_id, current_user.id)
    if project is None:
        return HTMLResponse("Проект не найден", status_code=404)

    task = await task_service.get_task(db, project_id, task_id)
    if task is None:
        return HTMLResponse("Задача не найдена", status_code=404)

    try:
        task_status = TaskStatus(new_status)
        task_data = TaskUpdate(status=task_status)
    except (ValueError, ValidationError):
        return RedirectResponse(
            f"/projects/{project_id}/tasks/{task_id}?error=invalid_status",
            status_code=status.HTTP_303_SEE_OTHER,
        )

    await task_service.update_task(db, task, task_data)

    return RedirectResponse(
        f"/projects/{project_id}/tasks/{task_id}",
        status_code=status.HTTP_303_SEE_OTHER,
    )


@router.post(
    "/projects/{project_id}/tasks/{task_id}/delete",
    include_in_schema=False,
)
async def delete_task_page(
    project_id: UUID,
    task_id: UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User | None = Depends(get_current_web_user),
):
    if current_user is None:
        return RedirectResponse(
            "/auth/login",
            status_code=status.HTTP_303_SEE_OTHER,
        )

    project = await get_project(db, project_id, current_user.id)
    if project is None:
        return HTMLResponse("Проект не найден", status_code=404)

    membership = await task_service.get_project_member(db, project_id, current_user.id)
    task = await task_service.get_task(db, project_id, task_id)

    if task is None:
        return HTMLResponse("Задача не найдена", status_code=404)

    if not (membership.role == ProjectRole.OWNER or task.creator_id == current_user.id):
        return HTMLResponse("Недостаточно прав", status_code=403)

    await task_service.delete_task(db, task)

    return RedirectResponse(
        f"/projects/{project_id}",
        status_code=status.HTTP_303_SEE_OTHER,
    )
