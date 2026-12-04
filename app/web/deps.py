from fastapi import Depends, Request
from jwt import InvalidTokenError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import decode_access_token
from app.db.session import get_db
from app.modules.users.models import User


async def get_current_web_user(
    request: Request,
    session: AsyncSession = Depends(get_db),
) -> User | None:
    token = request.cookies.get("access_token")

    if not token:
        return None

    try:
        user_id = decode_access_token(token)
    except (InvalidTokenError, ValueError):
        return None

    user = await session.get(User, user_id)

    if user is None or not user.is_active:
        return None

    return user
