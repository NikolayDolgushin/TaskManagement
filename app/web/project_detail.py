from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter, Depends, Form, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.db.session import get_db
from app.modules.projects.models import ProjectMember
from app.modules.projects.service import get_project, get_project_members
from app.modules.tasks import service as task_service
from app.modules.tasks.models import Task, TaskStatus
from app.modules.tasks.schemas import TaskCreate
from app.modules.users.models import User
from app.web.deps import get_current_web_user
from app.web.router import templates

router = APIRouter(tags=["web"])


@router.get(
    "/projects/{project_id}",
    response_class=HTMLResponse,
    include_in_schema=False,
)
async def project_detail_page(
    request: Request,
    project_id: UUID,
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
        return HTMLResponse(
            content="Проект не найден",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    await db.refresh(project, attribute_names=["owner"])

    membership_result = await db.execute(
        select(ProjectMember).where(
            ProjectMember.project_id == project.id,
            ProjectMember.user_id == current_user.id,
        )
    )
    current_membership = membership_result.scalar_one()

    members_result = await get_project_members(
        db=db,
        project_id=project.id,
        page=1,
        per_page=100,
        sort_by="role",
        order="asc",
    )

    members = members_result["items"]

    tasks_result = await db.execute(
        select(Task)
        .options(
            selectinload(Task.assignee),
            selectinload(Task.creator),
        )
        .where(Task.project_id == project.id)
        .order_by(Task.created_at.desc(), Task.id.asc())
    )
    tasks = list(tasks_result.scalars().all())

    total_tasks = len(tasks)
    completed_tasks = sum(task.status == TaskStatus.DONE for task in tasks)
    in_progress_tasks = sum(task.status == TaskStatus.IN_PROGRESS for task in tasks)
    todo_tasks = sum(task.status == TaskStatus.TODO for task in tasks)

    now = datetime.now(UTC)

    overdue_tasks = sum(
        task.due_date is not None and task.due_date < now and task.status != TaskStatus.DONE
        for task in tasks
    )

    return templates.TemplateResponse(
        request=request,
        name="projects/detail.html",
        context={
            "current_user": current_user,
            "project": project,
            "current_membership": current_membership,
            "members": members,
            "tasks": tasks,
            "now": now,
            "total_tasks": total_tasks,
            "completed_tasks": completed_tasks,
            "in_progress_tasks": in_progress_tasks,
            "todo_tasks": todo_tasks,
            "overdue_tasks": overdue_tasks,
        },
    )


@router.post(
    "/projects/{project_id}/tasks",
    include_in_schema=False,
)
async def create_project_task_page(
    project_id: UUID,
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

    project = await get_project(
        db=db,
        project_id=project_id,
        user_id=current_user.id,
    )

    if project is None:
        return HTMLResponse(
            content="Проект не найден",
            status_code=status.HTTP_404_NOT_FOUND,
        )

    try:
        parsed_assignee_id = UUID(assignee_id) if assignee_id else None

        parsed_due_date = datetime.fromisoformat(due_date).replace(tzinfo=UTC) if due_date else None

        task_data = TaskCreate(
            title=title,
            description=description.strip() or None,
            priority=priority,
            assignee_id=parsed_assignee_id,
            due_date=parsed_due_date,
        )
    except (ValueError, ValidationError):
        return RedirectResponse(
            f"/projects/{project_id}?error=invalid_task",
            status_code=status.HTTP_303_SEE_OTHER,
        )

    if task_data.assignee_id is not None:
        is_valid_assignee = await task_service.validate_assignee(
            db,
            project_id,
            task_data.assignee_id,
        )

        if not is_valid_assignee:
            return RedirectResponse(
                f"/projects/{project_id}?error=invalid_assignee",
                status_code=status.HTTP_303_SEE_OTHER,
            )

    await task_service.create_task(
        db=db,
        project_id=project_id,
        creator_id=current_user.id,
        data=task_data,
    )

    return RedirectResponse(
        f"/projects/{project_id}",
        status_code=status.HTTP_303_SEE_OTHER,
    )
