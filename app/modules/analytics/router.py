import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.session import get_db
from app.modules.analytics import service
from app.modules.analytics.schemas import (
    AnalyticsOverview,
    DeadlineAnalytics,
    MemberAnalytics,
    TaskAnalytics,
)
from app.modules.users.models import User

router = APIRouter(
    prefix="/projects/{project_id}/analytics",
    tags=["Analytics"],
)


@router.get(
    "/overview",
    response_model=AnalyticsOverview,
)
async def project_overview(
    project_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    await service.check_project_access(
        session,
        project_id,
        current_user.id,
    )

    return await service.get_overview(
        session,
        project_id,
    )


@router.get(
    "/tasks",
    response_model=TaskAnalytics,
)
async def project_task_analytics(
    project_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    await service.check_project_access(
        session,
        project_id,
        current_user.id,
    )

    return await service.get_task_analytics(
        session,
        project_id,
    )


@router.get(
    "/members",
    response_model=list[MemberAnalytics],
)
async def project_member_analytics(
    project_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    await service.check_project_access(
        session,
        project_id,
        current_user.id,
    )

    return await service.get_member_analytics(
        session,
        project_id,
    )


@router.get(
    "/deadlines",
    response_model=DeadlineAnalytics,
)
async def project_deadline_analytics(
    project_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    await service.check_project_access(
        session,
        project_id,
        current_user.id,
    )

    return await service.get_deadline_analytics(
        session,
        project_id,
    )
