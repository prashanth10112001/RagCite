from typing import Annotated
from uuid import UUID

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.rate_limit import RateLimitExceeded
from app.core.security import decode_access_token
from app.db.session import AsyncSessionLocal, get_db
from app.models import Conversation, Document, User, Workspace
from app.repositories import conversations, documents, users, workspaces
from app.services.llm.manager import LLMManager

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")

DBSession = Annotated[AsyncSession, Depends(get_db)]

AccessToken = Annotated[str, Depends(oauth2_scheme)]


async def get_current_user(
    token: AccessToken,
) -> User:
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired access token",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        user_id = decode_access_token(token)

    except (jwt.InvalidTokenError, ValueError) as exc:
        raise credentials_exception from exc

    async with AsyncSessionLocal() as session:
        user = await users.get_user_by_id(session, user_id)

    if user is None:
        raise credentials_exception

    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


async def require_owned_workspace(
    workspace_id: UUID,
    current_user: CurrentUser,
    session: DBSession,
) -> Workspace:
    workspace = await workspaces.get_owned_workspace(
        session,
        workspace_id,
        current_user.id,
    )

    if workspace is None:
        raise HTTPException(
            status_code=404,
            detail="Workspace not found",
        )

    return workspace


OwnedWorkspace = Annotated[
    Workspace,
    Depends(require_owned_workspace),
]


async def require_owned_document(
    document_id: UUID,
    current_user: CurrentUser,
    session: DBSession,
) -> Document:

    document = await documents.get_owned_document(
        session,
        document_id,
        current_user.id,
    )

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="Document not found",
        )

    return document


OwnedDocument = Annotated[
    Document,
    Depends(require_owned_document),
]


def get_llm_manager(request: Request) -> LLMManager:
    return request.app.state.llm_manager


LLMManagerDep = Annotated[
    LLMManager,
    Depends(get_llm_manager),
]


async def require_owned_conversation(
    conversation_id: UUID,
    current_user: CurrentUser,
    session: DBSession,
) -> Conversation:

    conversation = await conversations.get_owned_conversation(
        session,
        conversation_id,
        current_user.id,
    )

    if conversation is None:
        raise HTTPException(
            status_code=404,
            detail="Conversation not found",
        )

    return conversation


OwnedConversation = Annotated[
    Conversation,
    Depends(require_owned_conversation),
]


async def enforce_rate_limit(
    request: Request,
    key: str,
    limit: int,
) -> None:

    if not settings.rate_limit_enabled:
        return

    limiter = request.app.state.rate_limiter

    try:
        await limiter.check(
            key=key,
            limit=limit,
        )

    except RateLimitExceeded as exc:
        raise HTTPException(
            status_code=429,
            detail="Too many requests. Please try again later.",
            headers={
                "Retry-After": str(exc.retry_after),
            },
        ) from exc


async def limit_auth(
    request: Request,
) -> None:

    client_ip = request.client.host if request.client else "unknown"

    await enforce_rate_limit(
        request,
        key=f"auth:{client_ip}",
        limit=settings.rate_limit_auth_per_minute,
    )


async def limit_chat(
    request: Request,
    current_user: CurrentUser,
) -> None:

    await enforce_rate_limit(
        request,
        key=f"chat:{current_user.id}",
        limit=settings.rate_limit_chat_per_minute,
    )


async def limit_search(
    request: Request,
    current_user: CurrentUser,
) -> None:

    await enforce_rate_limit(
        request,
        key=f"search:{current_user.id}",
        limit=settings.rate_limit_search_per_minute,
    )


async def limit_upload(
    request: Request,
    current_user: CurrentUser,
) -> None:

    await enforce_rate_limit(
        request,
        key=f"upload:{current_user.id}",
        limit=settings.rate_limit_upload_per_minute,
    )
