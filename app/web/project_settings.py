from urllib.parse import quote
from uuid import UUID

from fastapi import APIRouter, Depends, Form, HTTPException, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.projects.schemas import ProjectUpdate
from app.modules.projects.service import (
    add_project_member,
    delete_project,
    get_project,
    get_project_member,
    get_project_members,
    remove_project_member,
    update_project,
)
from app.modules.users.models import User
from app.web.deps import get_current_web_user

router = APIRouter(tags=["web"])
templates = Jinja2Templates(directory="app/templates")


def settings_url(
    project_id: UUID,
    *,
    error: str | None = None,
    success: str | None = None,
) -> str:
    url = f"/projects/{project_id}/settings"

    if error:
        url += f"?error={quote(error)}"
    elif success:
        url += f"?success={quote(success)}"

    return url


async def get_owned_project(
    db: AsyncSession,
    project_id: UUID,
    user: User,
):
    project = await get_project(
        db=db,
        project_id=project_id,
        user_id=user.id,
    )

    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Проект не найден",
        )

    if project.owner_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Недостаточно прав",
        )

    return project


@router.get(
    "/projects/{project_id}/settings",
    response_class=HTMLResponse,
    include_in_schema=False,
)
async def project_settings_page(
    request: Request,
    project_id: UUID,
    current_user: User | None = Depends(get_current_web_user),
    db: AsyncSession = Depends(get_db),
):
    if current_user is None:
        return RedirectResponse("/auth/login", status_code=303)

    project = await get_owned_project(db, project_id, current_user)

    members_result = await get_project_members(
        db=db,
        project_id=project.id,
        page=1,
        per_page=100,
        sort_by="role",
        order="asc",
    )

    return templates.TemplateResponse(
        request=request,
        name="projects/settings.html",
        context={
            "current_user": current_user,
            "project": project,
            "members": members_result["items"],
            "error": request.query_params.get("error"),
            "success": request.query_params.get("success"),
        },
    )


@router.post(
    "/projects/{project_id}/settings/edit",
    include_in_schema=False,
)
async def edit_project(
    project_id: UUID,
    name: str = Form(...),
    description: str = Form(""),
    current_user: User | None = Depends(get_current_web_user),
    db: AsyncSession = Depends(get_db),
):
    if current_user is None:
        return RedirectResponse("/auth/login", status_code=303)

    project = await get_owned_project(db, project_id, current_user)

    try:
        data = ProjectUpdate(
            name=name,
            description=description.strip() or None,
        )
        await update_project(db, project, data)
    except ValueError:
        return RedirectResponse(
            settings_url(project_id, error="Проверьте название и описание проекта"),
            status_code=303,
        )

    return RedirectResponse(
        settings_url(project_id, success="Настройки проекта сохранены"),
        status_code=303,
    )


@router.post(
    "/projects/{project_id}/settings/members/add",
    include_in_schema=False,
)
async def add_member(
    project_id: UUID,
    email: str = Form(...),
    current_user: User | None = Depends(get_current_web_user),
    db: AsyncSession = Depends(get_db),
):
    if current_user is None:
        return RedirectResponse("/auth/login", status_code=303)

    project = await get_owned_project(db, project_id, current_user)
    normalized_email = email.strip().lower()

    if not normalized_email:
        return RedirectResponse(
            settings_url(project_id, error="Укажите электронную почту"),
            status_code=303,
        )

    result = await db.execute(
        select(User).where(func.lower(User.email) == normalized_email)
    )
    user = result.scalar_one_or_none()

    if user is None:
        return RedirectResponse(
            settings_url(project_id, error="Пользователь с такой почтой не найден"),
            status_code=303,
        )

    if user.id == project.owner_id:
        return RedirectResponse(
            settings_url(project_id, error="Владелец уже является участником проекта"),
            status_code=303,
        )

    try:
        await add_project_member(
            db=db,
            project_id=project.id,
            user_id=user.id,
        )
    except ValueError as exc:
        return RedirectResponse(
            settings_url(project_id, error=str(exc)),
            status_code=303,
        )

    return RedirectResponse(
        settings_url(project_id, success=f"Пользователь {user.email} добавлен"),
        status_code=303,
    )


@router.post(
    "/projects/{project_id}/settings/members/{user_id}/remove",
    include_in_schema=False,
)
async def remove_member(
    project_id: UUID,
    user_id: UUID,
    current_user: User | None = Depends(get_current_web_user),
    db: AsyncSession = Depends(get_db),
):
    if current_user is None:
        return RedirectResponse("/auth/login", status_code=303)

    project = await get_owned_project(db, project_id, current_user)

    if user_id == project.owner_id:
        return RedirectResponse(
            settings_url(project_id, error="Нельзя удалить владельца проекта"),
            status_code=303,
        )

    membership = await get_project_member(
        db=db,
        project_id=project.id,
        user_id=user_id,
    )

    if membership is None:
        return RedirectResponse(
            settings_url(project_id, error="Участник не найден"),
            status_code=303,
        )

    await remove_project_member(db, membership)

    return RedirectResponse(
        settings_url(project_id, success="Участник удалён из проекта"),
        status_code=303,
    )


@router.post(
    "/projects/{project_id}/settings/delete",
    include_in_schema=False,
)
async def delete_project_page(
    project_id: UUID,
    current_user: User | None = Depends(get_current_web_user),
    db: AsyncSession = Depends(get_db),
):
    if current_user is None:
        return RedirectResponse("/auth/login", status_code=303)

    project = await get_owned_project(db, project_id, current_user)

    await delete_project(db, project)

    return RedirectResponse("/projects/", status_code=303)