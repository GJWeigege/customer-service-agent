import json
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.api.auth import router as auth_router
from app.api.chat import router as chat_router
from app.api.knowledge import router as knowledge_router
from app.api.observability import router as observability_router
from app.auth.permissions import ROLE_PERMISSIONS
from app.core.config import get_settings
from app.core.logging_config import setup_logging
from app.core.middleware import TraceMiddleware
from app.db.migrations import run_migrations
from app.db.seed_tickets import seed_mock_tickets
from app.db.session import AsyncSessionLocal, engine

settings = get_settings()
setup_logging()
logger = logging.getLogger(__name__)

async def _sync_admin_permissions(conn) -> None:
    admin_perms = sorted(ROLE_PERMISSIONS["admin"])
    for required in ("observability:read", "handoff:manage", "feedback:write"):
        await conn.execute(
            text(
                """
                UPDATE users
                SET custom_permissions = CAST(:perms AS jsonb)
                WHERE role = 'admin'
                  AND (custom_permissions IS NULL
                       OR custom_permissions = '[]'::jsonb
                       OR NOT custom_permissions ? :required)
                """
            ),
            {"perms": json.dumps(admin_perms), "required": required},
        )


@asynccontextmanager
async def lifespan(_: FastAPI):
    await run_migrations()
    async with engine.begin() as conn:
        await _sync_admin_permissions(conn)
    async with AsyncSessionLocal() as db:
        seeded = await seed_mock_tickets(db)
        await db.commit()
        if seeded:
            logger.info("seeded %s mock tickets", seeded)
    logger.info("database initialized")
    yield


app = FastAPI(title=settings.app_name, version="0.3.0", lifespan=lifespan)
app.add_middleware(TraceMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(auth_router)
app.include_router(chat_router)
app.include_router(knowledge_router)
app.include_router(observability_router)


@app.get("/healthz", tags=["system"])
async def healthz() -> dict:
    db_ok = True
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
    except Exception:
        db_ok = False
    return {
        "status": "ok" if db_ok else "degraded",
        "env": settings.app_env,
        "db_ok": db_ok,
        "agent_enabled": settings.agent_enabled,
        "business_tools_enabled": settings.business_tools_enabled,
        "rag_hybrid_enabled": settings.rag_hybrid_enabled,
    }
