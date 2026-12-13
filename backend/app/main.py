from contextlib import asynccontextmanager
import logging
from typing import AsyncIterator

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.auth.routes import router as auth_router
from app.auth.supabase_auth import SupabaseAuthClient
from app.auth.token_verifier import SupabaseTokenVerifier
from app.core.config import get_settings
from app.db.pool import DatabaseRuntime
from app.platform.chat_routes import router as chat_router
from app.platform.cloud_routes import router as cloud_router
from app.platform.attachment_routes import router as attachment_router
from app.platform.document_job_routes import router as document_job_router
from app.platform.routes import router as platform_router
from app.platform.worker_routes import router as worker_router

logger = logging.getLogger(__name__)
settings = get_settings()


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
    database = DatabaseRuntime()
    try:
        await database.open(settings)
    except Exception:
        # Keep liveness and diagnostics available during a database outage.
        # Readiness remains false until a real database ping succeeds.
        database.pool = None
        logger.warning(
            "Database connection unavailable at startup; API is running in degraded mode"
        )
    application.state.database = database
    application.state.settings = settings
    application.state.token_verifier = SupabaseTokenVerifier(settings)
    auth_client = SupabaseAuthClient.from_settings(settings)
    application.state.supabase_auth = auth_client
    try:
        yield
    finally:
        if auth_client is not None:
            await auth_client.close()
        await database.close()


app = FastAPI(
    title="Zayron AI API",
    description="The server-side foundation for Zayron AI.",
    version="0.2.0",
    lifespan=lifespan,
)
app.include_router(auth_router)
app.include_router(platform_router)
app.include_router(chat_router)
app.include_router(cloud_router)
app.include_router(attachment_router)
app.include_router(document_job_router)
app.include_router(worker_router)


@app.get("/health", tags=["operations"])
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "zayron-api", "version": app.version}


@app.get("/ready", tags=["operations"])
async def readiness(request: Request) -> JSONResponse:
    database: DatabaseRuntime = request.app.state.database
    try:
        ready = await database.ping()
    except Exception:
        ready = False
    if not ready:
        return JSONResponse(
            status_code=503,
            content={"status": "not_ready", "database": "unavailable"},
        )
    return JSONResponse(
        status_code=200,
        content={"status": "ready", "database": "reachable"},
    )


@app.get("/config/status", tags=["operations"])
async def configuration_status() -> dict[str, object]:
    return {
        "environment": settings.environment,
        "integrations": settings.integration_status(),
    }
