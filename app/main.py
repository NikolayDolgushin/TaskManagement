from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.core.config import settings
from app.modules.analytics.router import router as analytics_router
from app.modules.auth.router import router as auth_router
from app.modules.projects.router import router as projects_router
from app.modules.tasks.router import router as tasks_router
from app.modules.users.router import router as users_router
from app.web.project_detail import router as web_project_detail_router
from app.web.projects import router as web_projects_router
from app.web.router import router as web_router
from app.web.tasks import router as web_tasks_router
from app.web.project_settings import router as web_project_settings_router
from app.web.profile import router as web_profile_router
from app.web.users import router as web_users_router
from app.web.analytics import router as web_analytics_router

app = FastAPI(title=settings.APP_NAME)

app.mount("/static", StaticFiles(directory="app/static"), name="static")

app.include_router(web_router)
app.include_router(web_projects_router)
app.include_router(web_project_detail_router)
app.include_router(web_tasks_router)
app.include_router(web_project_settings_router)
app.include_router(web_profile_router)
app.include_router(web_users_router)
app.include_router(web_analytics_router)


app.include_router(auth_router, prefix=settings.API_V1_PREFIX)
app.include_router(users_router, prefix=settings.API_V1_PREFIX)
app.include_router(projects_router, prefix=settings.API_V1_PREFIX)
app.include_router(tasks_router, prefix=settings.API_V1_PREFIX)
app.include_router(analytics_router, prefix=settings.API_V1_PREFIX)


@app.get("/health", tags=["health"])
async def health_check() -> dict[str, str]:
    return {"status": "ok", "service": "task-management"}
