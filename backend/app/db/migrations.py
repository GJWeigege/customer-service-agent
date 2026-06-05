import asyncio
import logging
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import text

from app.core.config import get_settings
from app.db.session import engine

logger = logging.getLogger(__name__)


def _alembic_config() -> Config:
    ini_path = Path(__file__).resolve().parents[2] / "alembic.ini"
    cfg = Config(str(ini_path))
    cfg.set_main_option("sqlalchemy.url", get_settings().database_url)
    return cfg


async def _legacy_db_needs_stamp() -> bool:
    """检测由 create_all 创建、尚未纳入 Alembic 管理的旧库。"""
    async with engine.connect() as conn:
        has_users = await conn.scalar(
            text(
                "SELECT EXISTS (SELECT 1 FROM information_schema.tables "
                "WHERE table_schema = 'public' AND table_name = 'users')"
            )
        )
        has_version = await conn.scalar(
            text(
                "SELECT EXISTS (SELECT 1 FROM information_schema.tables "
                "WHERE table_schema = 'public' AND table_name = 'alembic_version')"
            )
        )
    return bool(has_users and not has_version)


async def _repair_orphan_alembic_revision(cfg: Config) -> None:
    """修复指向已删除 revision 的 alembic_version 记录。"""
    async with engine.connect() as conn:
        current = await conn.scalar(
            text("SELECT version_num FROM alembic_version LIMIT 1")
        )
    if not current:
        return
    from alembic.script import ScriptDirectory

    known = {rev.revision for rev in ScriptDirectory.from_config(cfg).walk_revisions()}
    if current not in known:
        logger.warning("unknown alembic revision %s, resetting to 0001", current)
        await asyncio.to_thread(command.stamp, cfg, "0001")


async def run_migrations() -> None:
    """创建 pgvector 扩展并执行 Alembic 升级到最新版本。"""
    cfg = _alembic_config()
    if await _legacy_db_needs_stamp():
        logger.info("legacy database detected, stamping alembic revision 0001")
        await asyncio.to_thread(command.stamp, cfg, "0001")
    else:
        await _repair_orphan_alembic_revision(cfg)

    await asyncio.to_thread(command.upgrade, cfg, "head")
    logger.info("alembic migrations applied")
