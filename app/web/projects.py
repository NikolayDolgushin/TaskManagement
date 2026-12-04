from fastapi import APIRouter, Depends, Form, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.projects.models import ProjectMember
from app.modules.projects.schemas import ProjectCreate
from app.modules.projects.service import create_project, get_user_projects
from app.modules.tasks.models import Task
from app.modules.users.models import User
from app.web.deps import get_current_web_user

router = APIRouter(prefix="/projects", tags=["web"])
templates = Jinja2Templates(directory="app/templates")


async def get_project_cards(
    db: AsyncSession,
    user: User,
) -> list[dict]:
    result = await get_user_projects(
        db=db,
        user_id=user.id,
        page=1,
        per_page=100,
        sort_by="created_at",
        order="desc",
    )

    projects = result["items"]

    if not projects:
        return []

    project_ids = [project.id for project in projects]

    memberships_result = await db.execute(
        select(ProjectMember.project_id, ProjectMember.role).where(
            ProjectMember.user_id == user.id,
            ProjectMember.project_id.in_(project_ids),
        )
    )
    roles = {project_id: role for project_id, role in memberships_result.all()}

    tasks_result = await db.execute(
        select(Task.project_id, func.count(Task.id))
        .where(Task.project_id.in_(project_ids))
        .group_by(Task.project_id)
    )
    task_counts = {project_id: count for project_id, count in tasks_result.all()}

    return [
        {
            "project": project,
            "role": roles[project.id],
            "task_count": task_counts.get(project.id, 0),
        }
        for project in projects
    ]


@router.get("/", response_class=HTMLResponse, include_in_schema=False)
async def projects_page(
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User | None = Depends(get_current_web_user),
):
    if current_user is None:
        return RedirectResponse(
            "/auth/login",
            status_code=status.HTTP_303_SEE_OTHER,
        )

    project_cards = await get_project_cards(db, current_user)

    return templates.TemplateResponse(
        request=request,
        name="projects/list.html",
        context={
            "current_user": current_user,
            "projects": project_cards,
            "error": None,
        },
    )


@router.post("/", response_class=HTMLResponse, include_in_schema=False)
async def create_project_page(
    request: Request,
    name: str = Form(...),
    description: str = Form(""),
    db: AsyncSession = Depends(get_db),
    current_user: User | None = Depends(get_current_web_user),
):
    if current_user is None:
        return RedirectResponse(
            "/auth/login",
            status_code=status.HTTP_303_SEE_OTHER,
        )

    try:
        project_data = ProjectCreate(
            name=name,
            description=description.strip() or None,
        )
    except ValueError:
        return templates.TemplateResponse(
            request=request,
            name="projects/list.html",
            context={
                "current_user": current_user,
                "projects": await get_project_cards(db, current_user),
                "error": "Проверьте название проекта. Оно не должно быть пустым.",
            },
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        )

    project = await create_project(
        db=db,
        user=current_user,
        data=project_data,
    )

    return RedirectResponse(
        f"/projects/{project.id}",
        status_code=status.HTTP_303_SEE_OTHER,
    )
