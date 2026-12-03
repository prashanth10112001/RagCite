import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import literal, select
from sqlalchemy.exc import SQLAlchemyError

from app.api import (
    auth,
    chat,
    conversations,
    documents,
    search,
    workspaces,
)
from app.core.concurrency import ConcurrencyLimiter
from app.core.config import settings
from app.core.error_handlers import (
    register_exception_handlers,
)
from app.core.logging import configure_logging
from app.core.rate_limit import SlidingWindowRateLimiter
from app.db.session import AsyncSessionLocal, engine
from app.middleware.request_context import (
    RequestContextMiddleware,
)
from app.services.embeddings import (
    initialize_embedding_model,
)
from app.services.llm.manager import create_llm_manager
from app.services.recovery import recover_interrupted_jobs


configure_logging()

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):

    llm_manager = None

    app.state.rate_limiter = SlidingWindowRateLimiter(
        max_keys=settings.rate_limit_max_keys,
    )

    app.state.ingestion_limiter = ConcurrencyLimiter(settings.max_active_ingestions)

    app.state.chat_limiter = ConcurrencyLimiter(settings.max_active_chats)

    try:
        if settings.recover_interrupted_jobs_on_startup:
            await recover_interrupted_jobs()

        await initialize_embedding_model()

        llm_manager = create_llm_manager()

        app.state.llm_manager = llm_manager

        logger.info(
            "application_started service=%s environment=%s",
            settings.app_name,
            settings.app_env,
        )

        yield

    finally:
        try:
            if llm_manager is not None:
                await llm_manager.close()

        finally:
            await engine.dispose()

            logger.info(
                "application_shutdown service=%s",
                settings.app_name,
            )


app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    debug=settings.debug,
    lifespan=lifespan,
)


register_exception_handlers(app)


app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_allowed_origins,
    allow_credentials=False,
    allow_methods=[
        "GET",
        "POST",
        "DELETE",
        "OPTIONS",
    ],
    allow_headers=[
        "Authorization",
        "Content-Type",
        "Accept",
    ],
    expose_headers=[
        "X-Request-ID",
        "Retry-After",
    ],
)


app.add_middleware(RequestContextMiddleware)


app.include_router(auth.router, prefix="/api")
app.include_router(workspaces.router, prefix="/api")
app.include_router(documents.router, prefix="/api")
app.include_router(search.router, prefix="/api")
app.include_router(chat.router, prefix="/api")
app.include_router(conversations.router, prefix="/api")


@app.get("/health", tags=["Health"])
async def health_check():

    return {
        "status": "healthy",
        "service": settings.app_name,
    }


@app.get("/ready", tags=["Health"])
async def readiness_check():

    try:
        async with AsyncSessionLocal() as session:
            await session.execute(select(literal(1)))

        return {
            "status": "ready",
            "database": "connected",
        }

    except SQLAlchemyError:
        raise HTTPException(
            status_code=503,
            detail="Database unavailable",
        )
