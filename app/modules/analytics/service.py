import uuid
from datetime import UTC, datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.projects.models import Project, ProjectMember
from app.modules.tasks.models import Task, TaskPriority, TaskStatus
from app.modules.users.models import User


def count_case(condition):
    return func.sum(case((condition, 1), else_=0))


async def check_project_access(
    session: AsyncSession,
    project_id: uuid.UUID,
    user_id: uuid.UUID,
) -> Project:
    project = await session.get(Project, project_id)

    if project is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Проект не найден",
        )

    membership = await session.scalar(
        select(ProjectMember).where(
            ProjectMember.project_id == project_id,
            ProjectMember.user_id == user_id,
        )
    )

    if membership is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Проект не найден",
        )

    return project


async def get_overview(
    session: AsyncSession,
    project_id: uuid.UUID,
) -> dict:
    now = datetime.now(UTC)

    result = await session.execute(
        select(
            func.count(Task.id).label("total"),
            count_case(Task.status == TaskStatus.DONE).label("completed"),
            count_case(Task.status == TaskStatus.IN_PROGRESS).label("in_progress"),
            count_case(Task.status == TaskStatus.TODO).label("todo"),
            count_case((Task.due_date < now) & (Task.status != TaskStatus.DONE)).label("overdue"),
            count_case(Task.assignee_id.is_(None)).label("unassigned"),
            count_case(Task.priority == TaskPriority.HIGH).label("high_priority"),
        ).where(Task.project_id == project_id)
    )

    row = result.one()

    total = row.total or 0
    completed = row.completed or 0

    completion_rate = round(
        (completed / total * 100) if total > 0 else 0.0,
        2,
    )

    return {
        "project_id": project_id,
        "total_tasks": total,
        "completed_tasks": completed,
        "in_progress_tasks": row.in_progress or 0,
        "todo_tasks": row.todo or 0,
        "overdue_tasks": row.overdue or 0,
        "unassigned_tasks": row.unassigned or 0,
        "high_priority_tasks": row.high_priority or 0,
        "completion_rate": completion_rate,
    }


async def get_task_analytics(
    session: AsyncSession,
    project_id: uuid.UUID,
) -> dict:
    now = datetime.now(UTC)

    result = await session.execute(
        select(
            func.count(Task.id).label("total"),
            count_case(Task.status == TaskStatus.TODO).label("todo"),
            count_case(Task.status == TaskStatus.IN_PROGRESS).label("in_progress"),
            count_case(Task.status == TaskStatus.DONE).label("done"),
            count_case(Task.priority == TaskPriority.LOW).label("low"),
            count_case(Task.priority == TaskPriority.MEDIUM).label("medium"),
            count_case(Task.priority == TaskPriority.HIGH).label("high"),
            count_case((Task.due_date < now) & (Task.status != TaskStatus.DONE)).label("overdue"),
            count_case(Task.assignee_id.is_(None)).label("unassigned"),
        ).where(Task.project_id == project_id)
    )

    row = result.one()

    return {
        "project_id": project_id,
        "total_tasks": row.total or 0,
        "statuses": {
            "todo": row.todo or 0,
            "in_progress": row.in_progress or 0,
            "done": row.done or 0,
        },
        "priorities": {
            "low": row.low or 0,
            "medium": row.medium or 0,
            "high": row.high or 0,
        },
        "overdue_tasks": row.overdue or 0,
        "unassigned_tasks": row.unassigned or 0,
    }


async def get_member_analytics(
    session: AsyncSession,
    project_id: uuid.UUID,
) -> list[dict]:
    now = datetime.now(UTC)

    query = (
        select(
            ProjectMember.user_id,
            ProjectMember.role,
            User.first_name,
            User.last_name,
            func.count(Task.id).label("total"),
            count_case(Task.status == TaskStatus.DONE).label("completed"),
            count_case(Task.status == TaskStatus.IN_PROGRESS).label("in_progress"),
            count_case(Task.status == TaskStatus.TODO).label("todo"),
            count_case((Task.due_date < now) & (Task.status != TaskStatus.DONE)).label("overdue"),
        )
        .join(User, ProjectMember.user_id == User.id)
        .outerjoin(
            Task,
            (Task.project_id == ProjectMember.project_id)
            & (Task.assignee_id == ProjectMember.user_id),
        )
        .where(ProjectMember.project_id == project_id)
        .group_by(
            ProjectMember.user_id,
            ProjectMember.role,
            User.first_name,
            User.last_name,
        )
        .order_by(ProjectMember.role, User.last_name, User.first_name)
    )

    result = await session.execute(query)

    return [
        {
            "user_id": row.user_id,
            "first_name": row.first_name,
            "last_name": row.last_name,
            "role": row.role.value,
            "total_tasks": row.total or 0,
            "completed_tasks": row.completed or 0,
            "in_progress_tasks": row.in_progress or 0,
            "todo_tasks": row.todo or 0,
            "overdue_tasks": row.overdue or 0,
        }
        for row in result.all()
    ]


async def get_deadline_analytics(
    session: AsyncSession,
    project_id: uuid.UUID,
) -> dict:
    now = datetime.now(UTC)

    today_start = now.replace(
        hour=0,
        minute=0,
        second=0,
        microsecond=0,
    )
    tomorrow = today_start + timedelta(days=1)
    week_end = today_start + timedelta(days=7)

    result = await session.execute(
        select(
            count_case((Task.due_date < now) & (Task.status != TaskStatus.DONE)).label("overdue"),
            count_case(
                (Task.due_date >= today_start)
                & (Task.due_date < tomorrow)
                & (Task.status != TaskStatus.DONE)
            ).label("due_today"),
            count_case(
                (Task.due_date >= tomorrow)
                & (Task.due_date < week_end)
                & (Task.status != TaskStatus.DONE)
            ).label("due_this_week"),
            count_case((Task.due_date >= week_end) & (Task.status != TaskStatus.DONE)).label(
                "due_later"
            ),
            count_case(Task.due_date.is_(None) & (Task.status != TaskStatus.DONE)).label(
                "no_deadline"
            ),
            count_case(Task.status == TaskStatus.DONE).label("completed"),
        ).where(Task.project_id == project_id)
    )

    row = result.one()

    return {
        "project_id": project_id,
        "overdue": row.overdue or 0,
        "due_today": row.due_today or 0,
        "due_this_week": row.due_this_week or 0,
        "due_later": row.due_later or 0,
        "no_deadline": row.no_deadline or 0,
        "completed": row.completed or 0,
    }
