from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from sqlalchemy import select, literal
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import settings
from app.db.session import engine, AsyncSessionLocal
from app.api import auth, workspaces


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    await engine.dispose()


app = FastAPI(
    title=settings.app_name,
    version="0.1.0",
    debug=settings.debug,
    lifespan=lifespan,
)

app.include_router(auth.router, prefix="/api")
app.include_router(workspaces.router, prefix="/api")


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
