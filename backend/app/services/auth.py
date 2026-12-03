from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from starlette.concurrency import run_in_threadpool

from app.core.security import (
    hash_password,
    verify_password,
    create_access_token,
)
from app.models import User
from app.repositories import users
from app.schemas.auth import UserRegister


DUMMY_PASSWORD_HASH = hash_password("ragcite-dummy-password")


async def register_user(
    session: AsyncSession,
    data: UserRegister,
) -> User:
    hashed_password = await run_in_threadpool(
        hash_password,
        data.password,
    )

    try:
        async with session.begin():
            existing_user = await users.get_user_by_email(
                session,
                data.email,
            )

            if existing_user:
                raise HTTPException(
                    status_code=409,
                    detail="Email already registered",
                )

            user = await users.create_user(
                session,
                data.email,
                hashed_password,
            )

    except IntegrityError as exc:
        if getattr(exc.orig, "sqlstate", None) != "23505":
            raise

        raise HTTPException(
            status_code=409,
            detail="Email already registered",
        ) from exc

    return user


async def authenticate_user(
    session: AsyncSession,
    email: str,
    password: str,
) -> str:
    async with session.begin():
        user = await users.get_user_by_email(session, email)

    hashed_password = user.password_hash if user else DUMMY_PASSWORD_HASH

    valid_password = await run_in_threadpool(
        verify_password,
        password,
        hashed_password,
    )

    if user is None or not valid_password:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return create_access_token(user.id)
