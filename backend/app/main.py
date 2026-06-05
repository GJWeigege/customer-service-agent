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
from app.core.config import get_settings
from app.core.logging_config import setup_logging
from app.core.middleware import SecurityHeadersMiddleware, TraceMiddleware
from app.db.migrations import run_migrations
from app.db.seed_tickets import seed_mock_tickets
from app.db.session import AsyncSessionLocal, engine

settings = get_settings()
setup_logging()
logger = logging.getLogger(__name__)

_LEGACY_ADMIN_PERMS = ("observability:read", "handoff:manage", "feedback:write")


async def _sync_admin_permissions(conn) -> None:
    """为旧库管理员合并缺失权限，不覆盖其已有 custom_permissions。"""
    rows = (
        await conn.execute(
            text("SELECT id, custom_permissions FROM users WHERE role = 'admin'")
        )
    ).mappings().all()
    for row in rows:
        current = set(row["custom_permissions"] or [])
        missing = [perm for perm in _LEGACY_ADMIN_PERMS if perm not in current]
        if not missing:
            continue
        merged = sorted(current | set(missing))
        await conn.execute(
            text(
                """
                UPDATE users
                SET custom_permissions = CAST(:perms AS jsonb)
                WHERE id = :user_id
                """
            ),
            {"perms": json.dumps(merged), "user_id": row["id"]},
        )


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings.validate_auth_secret_for_env()
    settings.validate_cors_origins_for_env()
    if not settings.cors_origin_list():
        logger.warning("CORS_ORIGINS 为空，浏览器跨域请求将被拒绝。")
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


_deployed = settings.is_deployed_env()

app = FastAPI(
    title=settings.app_name,
    version="0.3.0",
    lifespan=lifespan,
    docs_url=None if _deployed else "/docs",
    redoc_url=None if _deployed else "/redoc",
    openapi_url=None if _deployed else "/openapi.json",
)
app.add_middleware(TraceMiddleware)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list(),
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
    status = "ok" if db_ok else "degraded"
    if settings.app_env in ("dev", "test"):
        return {
            "status": status,
            "env": settings.app_env,
            "db_ok": db_ok,
            "agent_enabled": settings.agent_enabled,
            "business_tools_enabled": settings.business_tools_enabled,
            "rag_hybrid_enabled": settings.rag_hybrid_enabled,
        }
    return {"status": status}
