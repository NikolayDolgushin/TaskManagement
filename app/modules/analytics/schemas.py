import uuid

from pydantic import BaseModel


class AnalyticsOverview(BaseModel):
    project_id: uuid.UUID

    total_tasks: int
    completed_tasks: int
    in_progress_tasks: int
    todo_tasks: int

    overdue_tasks: int
    unassigned_tasks: int
    high_priority_tasks: int

    completion_rate: float


class TaskStatusStatistics(BaseModel):
    todo: int
    in_progress: int
    done: int


class TaskPriorityStatistics(BaseModel):
    low: int
    medium: int
    high: int


class TaskAnalytics(BaseModel):
    project_id: uuid.UUID
    total_tasks: int

    statuses: TaskStatusStatistics
    priorities: TaskPriorityStatistics

    overdue_tasks: int
    unassigned_tasks: int


class MemberAnalytics(BaseModel):
    user_id: uuid.UUID
    first_name: str
    last_name: str
    role: str

    total_tasks: int
    completed_tasks: int
    in_progress_tasks: int
    todo_tasks: int
    overdue_tasks: int


class DeadlineAnalytics(BaseModel):
    project_id: uuid.UUID

    overdue: int
    due_today: int
    due_this_week: int
    due_later: int
    no_deadline: int
    completed: int
