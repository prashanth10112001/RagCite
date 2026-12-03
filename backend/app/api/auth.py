from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm

from app.api.dependencies import CurrentUser, DBSession, limit_auth
from app.schemas.auth import (
    TokenResponse,
    UserRegister,
    UserResponse,
)
from app.services import auth as auth_service

router = APIRouter(
    prefix="/auth",
    tags=["Authentication"],
)


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(limit_auth)],
)
async def register(
    data: UserRegister,
    session: DBSession,
):
    return await auth_service.register_user(session, data)


@router.post(
    "/login",
    response_model=TokenResponse,
    dependencies=[Depends(limit_auth)],
)
async def login(
    form: Annotated[OAuth2PasswordRequestForm, Depends()],
    session: DBSession,
):
    if len(form.username) > 255 or len(form.password) > 128:
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = await auth_service.authenticate_user(
        session,
        form.username,
        form.password,
    )

    return TokenResponse(access_token=token)


@router.get("/me", response_model=UserResponse)
async def get_me(current_user: CurrentUser):
    return current_user
