from math import ceil
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import asc, desc, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password, verify_password
from app.modules.users.models import GlobalRole, User
from app.modules.users.schemas import UserUpdate


async def update_user(
    db: AsyncSession,
    user: User,
    user_data: UserUpdate,
) -> User:
    updates = user_data.model_dump(exclude_unset=True)

    for field, value in updates.items():
        if value is not None:
            setattr(user, field, value.strip())

    await db.commit()
    await db.refresh(user)

    return user


async def change_user_password(
    db: AsyncSession,
    user: User,
    current_password: str,
    new_password: str,
) -> None:
    if not verify_password(current_password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Текущий пароль указан неверно",
        )

    if current_password == new_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Новый пароль должен отличаться от текущего",
        )

    user.password_hash = hash_password(new_password)

    await db.commit()


async def get_user_by_id(
    db: AsyncSession,
    user_id: UUID,
) -> User | None:
    return await db.get(User, user_id)


async def get_users(
    db: AsyncSession,
    page: int = 1,
    page_size: int = 20,
    search: str | None = None,
    role: GlobalRole | None = None,
    is_active: bool | None = None,
    created_after=None,
    created_before=None,
    sort_by: str = "created_at",
    sort_order: str = "desc",
) -> dict:
    filters = []

    if search:
        search_pattern = f"%{search.strip()}%"
        filters.append(
            or_(
                User.first_name.ilike(search_pattern),
                User.last_name.ilike(search_pattern),
                User.email.ilike(search_pattern),
            )
        )

    if role is not None:
        filters.append(User.role == role)

    if is_active is not None:
        filters.append(User.is_active.is_(is_active))

    if created_after is not None:
        filters.append(User.created_at >= created_after)

    if created_before is not None:
        filters.append(User.created_at <= created_before)

    sort_columns = {
        "first_name": User.first_name,
        "last_name": User.last_name,
        "email": User.email,
        "created_at": User.created_at,
    }

    sort_column = sort_columns[sort_by]
    order_expression = asc(sort_column) if sort_order == "asc" else desc(sort_column)

    count_query = select(func.count()).select_from(User).where(*filters)

    total = await db.scalar(count_query) or 0

    users_query = (
        select(User)
        .where(*filters)
        .order_by(order_expression, User.id)
        .offset((page - 1) * page_size)
        .limit(page_size)
    )

    result = await db.scalars(users_query)
    users = list(result.all())

    return {
        "items": users,
        "total": total,
        "page": page,
        "page_size": page_size,
        "pages": ceil(total / page_size),
    }


async def update_user_status(
    db: AsyncSession,
    user: User,
    is_active: bool,
) -> User:
    user.is_active = is_active

    await db.commit()
    await db.refresh(user)

    return user


async def update_user_role(
    db: AsyncSession,
    user: User,
    role: GlobalRole,
) -> User:
    user.role = role

    await db.commit()
    await db.refresh(user)

    return user


async def deactivate_user(
    db: AsyncSession,
    user: User,
) -> None:
    # Пока не удаляем запись физически.
    # Это важно, поскольку пользователь может быть
    # связан с проектами и задачами.
    user.is_active = False

    await db.commit()
