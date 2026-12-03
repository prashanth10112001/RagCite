from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from sqlalchemy import select, literal
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import settings
from app.db.session import engine, AsyncSessionLocal
from app.api import auth, workspaces, documents, search, chat, conversations

from app.services.embeddings import initialize_embedding_model
from app.services.llm.manager import create_llm_manager

import logging


@asynccontextmanager
async def lifespan(app: FastAPI):
    llm_manager = None

    try:
        await initialize_embedding_model()

        llm_manager = create_llm_manager()
        app.state.llm_manager = llm_manager

        yield

    finally:
        try:
            if llm_manager is not None:
                await llm_manager.close()
        finally:
            await engine.dispose()


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)

app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    debug=settings.debug,
    lifespan=lifespan,
)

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
