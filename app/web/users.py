from urllib.parse import urlencode
from uuid import UUID

from fastapi import APIRouter, Depends, Form, HTTPException, Query, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.modules.users.models import GlobalRole, User
from app.modules.users.service import (
    get_user_by_id,
    get_users,
    update_user_role,
    update_user_status,
)
from app.web.deps import get_current_web_user

router = APIRouter(tags=["web"])
templates = Jinja2Templates(directory="app/templates")


def require_admin(user: User | None) -> User:
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Необходима авторизация",
        )

    if user.role != GlobalRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Доступ разрешён только администраторам",
        )

    return user


def users_list_url(
    page: int,
    search: str | None,
    role: GlobalRole | None,
    is_active: bool | None,
    sort_by: str,
    sort_order: str,
) -> str:
    params: dict[str, str | int] = {
        "page": page,
        "sort_by": sort_by,
        "sort_order": sort_order,
    }

    if search:
        params["search"] = search
    if role:
        params["role"] = role.value
    if is_active is not None:
        params["is_active"] = str(is_active).lower()

    return f"/users?{urlencode(params)}"


@router.get(
    "/users",
    response_class=HTMLResponse,
    include_in_schema=False,
)
async def users_page(
    request: Request,
    page: int = Query(default=1, ge=1),
    search: str = Query(default="", max_length=255),
    role_filter: str = Query(default="", alias="role"),
    status_filter: str = Query(default="", alias="is_active"),
    sort_by: str = Query(
        default="created_at",
        pattern="^(first_name|last_name|email|created_at)$",
    ),
    sort_order: str = Query(
        default="desc",
        pattern="^(asc|desc)$",
    ),
    current_user: User | None = Depends(get_current_web_user),
    db: AsyncSession = Depends(get_db),
):
    if current_user is None:
        return RedirectResponse("/auth/login", status_code=303)

    require_admin(current_user)

    # Пустые значения фильтров преобразуем в None.
    search = search.strip() or None

    try:
        role = GlobalRole(role_filter) if role_filter else None
    except ValueError:
        raise HTTPException(
            status_code=422,
            detail="Некорректная роль пользователя",
        )

    if status_filter == "":
        is_active = None
    elif status_filter.lower() == "true":
        is_active = True
    elif status_filter.lower() == "false":
        is_active = False
    else:
        raise HTTPException(
            status_code=422,
            detail="Некорректный статус пользователя",
        )

    result = await get_users(
        db=db,
        page=page,
        page_size=20,
        search=search,
        role=role,
        is_active=is_active,
        sort_by=sort_by,
        sort_order=sort_order,
    )

    prev_url = (
        users_list_url(
            page - 1,
            search,
            role,
            is_active,
            sort_by,
            sort_order,
        )
        if page > 1
        else None
    )

    next_url = (
        users_list_url(
            page + 1,
            search,
            role,
            is_active,
            sort_by,
            sort_order,
        )
        if page < result["pages"]
        else None
    )

    return templates.TemplateResponse(
        request=request,
        name="users/list.html",
        context={
            "current_user": current_user,
            "users": result["items"],
            "total": result["total"],
            "page": result["page"],
            "pages": result["pages"],
            "search": search or "",
            "selected_role": role.value if role else "",
            "selected_status": (
                str(is_active).lower() if is_active is not None else ""
            ),
            "sort_by": sort_by,
            "sort_order": sort_order,
            "prev_url": prev_url,
            "next_url": next_url,
        },
    )


@router.get(
    "/users/{user_id}",
    response_class=HTMLResponse,
    include_in_schema=False,
)
async def user_detail_page(
    request: Request,
    user_id: UUID,
    current_user: User | None = Depends(get_current_web_user),
    db: AsyncSession = Depends(get_db),
):
    if current_user is None:
        return RedirectResponse("/auth/login", status_code=303)

    require_admin(current_user)

    user = await get_user_by_id(db, user_id)

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Пользователь не найден",
        )

    return templates.TemplateResponse(
        request=request,
        name="users/detail.html",
        context={
            "current_user": current_user,
            "user": user,
            "error": request.query_params.get("error"),
            "success": request.query_params.get("success"),
            "is_self": user.id == current_user.id,
        },
    )


@router.post(
    "/users/{user_id}/status",
    include_in_schema=False,
)
async def change_user_status_page(
    user_id: UUID,
    is_active: bool = Form(...),
    current_user: User | None = Depends(get_current_web_user),
    db: AsyncSession = Depends(get_db),
):
    if current_user is None:
        return RedirectResponse("/auth/login", status_code=303)

    admin = require_admin(current_user)
    user = await get_user_by_id(db, user_id)

    if user is None:
        raise HTTPException(status_code=404, detail="Пользователь не найден")

    if user.id == admin.id and not is_active:
        return RedirectResponse(
            f"/users/{user_id}?error=Нельзя заблокировать собственный аккаунт",
            status_code=303,
        )

    await update_user_status(db, user, is_active)

    message = "Аккаунт активирован" if is_active else "Аккаунт заблокирован"

    return RedirectResponse(
        f"/users/{user_id}?success={message.replace(' ', '+')}",
        status_code=303,
    )


@router.post(
    "/users/{user_id}/role",
    include_in_schema=False,
)
async def change_user_role_page(
    user_id: UUID,
    role: str = Form(...),
    current_user: User | None = Depends(get_current_web_user),
    db: AsyncSession = Depends(get_db),
):
    if current_user is None:
        return RedirectResponse("/auth/login", status_code=303)

    admin = require_admin(current_user)
    user = await get_user_by_id(db, user_id)

    if user is None:
        raise HTTPException(status_code=404, detail="Пользователь не найден")

    try:
        new_role = GlobalRole(role)
    except ValueError:
        return RedirectResponse(
            f"/users/{user_id}?error=Некорректная+роль",
            status_code=303,
        )

    if user.id == admin.id and new_role != admin.role:
        return RedirectResponse(
            f"/users/{user_id}?error=Нельзя+изменить+собственную+роль",
            status_code=303,
        )

    await update_user_role(db, user, new_role)

    return RedirectResponse(
        f"/users/{user_id}?success=Роль+пользователя+обновлена",
        status_code=303,
    )

def user_detail_url(
    user_id: UUID,
    *,
    error: str | None = None,
    success: str | None = None,
) -> str:
    message = {"error": error} if error else {"success": success}
    return f"/users/{user_id}?{urlencode(message)}"