from fastapi import APIRouter, Depends, Form, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.security import create_access_token
from app.db.session import get_db
from app.modules.auth.schemas import UserCreate, UserLogin
from app.modules.auth.service import authenticate_user, register_user
from app.web.deps import get_current_web_user

router = APIRouter(tags=["web"])

templates = Jinja2Templates(directory="app/templates")


def set_auth_cookie(response: RedirectResponse, user_id) -> None:
    token = create_access_token(user_id=user_id)

    response.set_cookie(
        key="access_token",
        value=token,
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        httponly=True,
        secure=settings.APP_ENV == "production",
        samesite="lax",
        path="/",
    )


@router.get("/", response_class=HTMLResponse, include_in_schema=False)
async def home(
    request: Request,
    current_user=Depends(get_current_web_user),
):
    return templates.TemplateResponse(
        request=request,
        name="home.html",
        context={"current_user": current_user},
    )


@router.get("/auth/login", response_class=HTMLResponse, include_in_schema=False)
async def login_page(
    request: Request,
    current_user=Depends(get_current_web_user),
):
    if current_user:
        return RedirectResponse("/", status_code=status.HTTP_303_SEE_OTHER)

    return templates.TemplateResponse(
        request=request,
        name="auth/login.html",
        context={"current_user": None, "error": None},
    )


@router.post("/auth/login", response_class=HTMLResponse, include_in_schema=False)
async def login(
    request: Request,
    email: str = Form(...),
    password: str = Form(...),
    db: AsyncSession = Depends(get_db),
):
    try:
        user_data = UserLogin.model_validate(
            {
                "email": email,
                "password": password,
            }
        )
    except ValidationError:
        return templates.TemplateResponse(
            request=request,
            name="auth/login.html",
            context={
                "current_user": None,
                "error": "Проверьте правильность введённых данных",
            },
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    user = await authenticate_user(
        db=db,
        email=str(user_data.email),
        password=user_data.password,
    )

    if user is None:
        return templates.TemplateResponse(
            request=request,
            name="auth/login.html",
            context={
                "current_user": None,
                "error": "Неверный email или пароль",
            },
            status_code=status.HTTP_401_UNAUTHORIZED,
        )

    response = RedirectResponse("/", status_code=status.HTTP_303_SEE_OTHER)
    set_auth_cookie(response, user.id)

    return response


@router.get("/auth/register", response_class=HTMLResponse, include_in_schema=False)
async def register_page(
    request: Request,
    current_user=Depends(get_current_web_user),
):
    if current_user:
        return RedirectResponse("/", status_code=status.HTTP_303_SEE_OTHER)

    return templates.TemplateResponse(
        request=request,
        name="auth/register.html",
        context={"current_user": None, "error": None},
    )


@router.post("/auth/register", response_class=HTMLResponse, include_in_schema=False)
async def register(
    request: Request,
    email: str = Form(...),
    password: str = Form(...),
    first_name: str = Form(...),
    last_name: str = Form(...),
    db: AsyncSession = Depends(get_db),
):
    try:
        user_data = UserCreate.model_validate(
            {
                "email": email,
                "password": password,
                "first_name": first_name,
                "last_name": last_name,
            }
        )
    except ValidationError:
        return templates.TemplateResponse(
            request=request,
            name="auth/register.html",
            context={
                "current_user": None,
                "error": "Проверьте введённые данные. Пароль должен содержать не менее 8 символов.",
            },
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    try:
        user = await register_user(db=db, user_data=user_data)
    except Exception as exc:
        from fastapi import HTTPException

        if isinstance(exc, HTTPException) and exc.status_code == status.HTTP_409_CONFLICT:
            return templates.TemplateResponse(
                request=request,
                name="auth/register.html",
                context={
                    "current_user": None,
                    "error": exc.detail,
                },
                status_code=status.HTTP_409_CONFLICT,
            )
        raise

    response = RedirectResponse("/", status_code=status.HTTP_303_SEE_OTHER)
    set_auth_cookie(response, user.id)

    return response


@router.post("/auth/logout", include_in_schema=False)
async def logout():
    response = RedirectResponse("/", status_code=status.HTTP_303_SEE_OTHER)
    response.delete_cookie(
        key="access_token",
        path="/",
        httponly=True,
        secure=settings.APP_ENV == "production",
        samesite="lax",
    )
    return response
