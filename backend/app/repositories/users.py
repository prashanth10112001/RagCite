from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import User


async def get_user_by_id(
    session: AsyncSession,
    user_id: UUID,
) -> User | None:
    return await session.get(User, user_id)


async def get_user_by_email(
    session: AsyncSession,
    email: str,
) -> User | None:
    stmt = select(User).where(User.email == email.lower())

    return await session.scalar(stmt)


async def create_user(
    session: AsyncSession,
    email: str,
    password_hash: str,
) -> User:
    user = User(
        email=email.lower(),
        password_hash=password_hash,
    )

    session.add(user)
    await session.flush()
    await session.refresh(user)

    return user
