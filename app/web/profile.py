from urllib.parse import quote

from fastapi import APIRouter, Depends, Form, Request, status
from fastapi.exceptions import HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.users.models import User
from app.modules.users.schemas import PasswordChange, UserUpdate
from app.modules.users.service import change_user_password, update_user
from app.web.deps import get_current_web_user

router = APIRouter(tags=["web"])
templates = Jinja2Templates(directory="app/templates")


def profile_url(
    *,
    error: str | None = None,
    success: str | None = None,
) -> str:
    if error:
        return f"/profile?error={quote(error)}"

    if success:
        return f"/profile?success={quote(success)}"

    return "/profile"


@router.get(
    "/profile",
    response_class=HTMLResponse,
    include_in_schema=False,
)
async def profile_page(
    request: Request,
    current_user: User | None = Depends(get_current_web_user),
):
    if current_user is None:
        return RedirectResponse(
            "/auth/login",
            status_code=status.HTTP_303_SEE_OTHER,
        )

    return templates.TemplateResponse(
        request=request,
        name="profile.html",
        context={
            "current_user": current_user,
            "error": request.query_params.get("error"),
            "success": request.query_params.get("success"),
        },
    )


@router.post(
    "/profile/edit",
    include_in_schema=False,
)
async def edit_profile(
    first_name: str = Form(...),
    last_name: str = Form(...),
    current_user: User | None = Depends(get_current_web_user),
    db: AsyncSession = Depends(get_db),
):
    if current_user is None:
        return RedirectResponse(
            "/auth/login",
            status_code=status.HTTP_303_SEE_OTHER,
        )

    first_name = first_name.strip()
    last_name = last_name.strip()

    try:
        user_data = UserUpdate(
            first_name=first_name,
            last_name=last_name,
        )
    except ValidationError:
        return RedirectResponse(
            profile_url(error="Проверьте имя и фамилию. Максимальная длина — 100 символов."),
            status_code=status.HTTP_303_SEE_OTHER,
        )

    if not first_name or not last_name:
        return RedirectResponse(
            profile_url(error="Имя и фамилия не могут быть пустыми"),
            status_code=status.HTTP_303_SEE_OTHER,
        )

    await update_user(
        db=db,
        user=current_user,
        user_data=user_data,
    )

    return RedirectResponse(
        profile_url(success="Данные профиля обновлены"),
        status_code=status.HTTP_303_SEE_OTHER,
    )


@router.post(
    "/profile/password",
    include_in_schema=False,
)
async def edit_password(
    current_password: str = Form(...),
    new_password: str = Form(...),
    confirm_password: str = Form(...),
    current_user: User | None = Depends(get_current_web_user),
    db: AsyncSession = Depends(get_db),
):
    if current_user is None:
        return RedirectResponse(
            "/auth/login",
            status_code=status.HTTP_303_SEE_OTHER,
        )

    if new_password != confirm_password:
        return RedirectResponse(
            profile_url(error="Новый пароль и подтверждение не совпадают"),
            status_code=status.HTTP_303_SEE_OTHER,
        )

    try:
        password_data = PasswordChange(
            current_password=current_password,
            new_password=new_password,
        )
    except ValidationError:
        return RedirectResponse(
            profile_url(error="Новый пароль должен содержать от 8 до 128 символов"),
            status_code=status.HTTP_303_SEE_OTHER,
        )

    try:
        await change_user_password(
            db=db,
            user=current_user,
            current_password=password_data.current_password,
            new_password=password_data.new_password,
        )
    except HTTPException as exc:
        return RedirectResponse(
            profile_url(error=str(exc.detail)),
            status_code=status.HTTP_303_SEE_OTHER,
        )

    return RedirectResponse(
        profile_url(success="Пароль успешно изменён"),
        status_code=status.HTTP_303_SEE_OTHER,
    )