
from uuid import UUID

from fastapi import APIRouter, Depends, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.analytics import service as analytics_service
from app.modules.users.models import User
from app.web.deps import get_current_web_user
from app.web.router import templates

router = APIRouter(tags=["web"])


@router.get(
    "/projects/{project_id}/analytics",
    response_class=HTMLResponse,
    include_in_schema=False,
)
async def project_analytics_page(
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

    project = await analytics_service.check_project_access(
        db,
        project_id,
        current_user.id,
    )

    overview = await analytics_service.get_overview(db, project_id)
    tasks = await analytics_service.get_task_analytics(db, project_id)
    members = await analytics_service.get_member_analytics(db, project_id)
    deadlines = await analytics_service.get_deadline_analytics(db, project_id)

    return templates.TemplateResponse(
        request=request,
        name="analytics/project.html",
        context={
            "current_user": current_user,
            "project": project,
            "overview": overview,
            "tasks": tasks,
            "members": members,
            "deadlines": deadlines,
        },
    )
