import uuid
from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import ChatMessage, ChatSession

WAITING_USER_ACK = "您的消息已收到，正在排队等待人工客服，请稍候…"
HUMAN_ACTIVE_ACK = "消息已发送，人工客服将回复您。"
HANDOFF_READABLE_STATUSES = frozenset({"waiting_human", "human_active"})


def assert_session_readable(session: ChatSession, user_id: str, permissions: set[str]) -> None:
    if "session:read:all" in permissions:
        return
    if "session:read:own" not in permissions and "handoff:manage" not in permissions:
        raise HTTPException(status_code=403, detail="无权读取会话。")
    if session.user_id == user_id:
        return
    if "handoff:manage" in permissions and session.status in HANDOFF_READABLE_STATUSES:
        return
    raise HTTPException(status_code=403, detail="无权读取该会话。")


class HandoffService:
    @staticmethod
    def touch_session(session: ChatSession) -> None:
        session.updated_at = datetime.now(timezone.utc)

    async def request_handoff(self, db: AsyncSession, session: ChatSession, reason: str | None = None) -> ChatSession:
        if session.status == "human_active":
            raise HTTPException(status_code=400, detail="会话已在人工接待中。")
        session.status = "waiting_human"
        session.handoff_requested_at = datetime.now(timezone.utc)
        self.touch_session(session)
        await db.flush()
        system_msg = ChatMessage(
            session_id=session.id,
            role="system",
            content=reason or "用户请求转接人工客服，请稍候…",
        )
        db.add(system_msg)
        await db.commit()
        await db.refresh(session)
        return session

    async def record_waiting_ack(self, db: AsyncSession, session: ChatSession) -> str:
        self.touch_session(session)
        last = (
            await db.scalars(
                select(ChatMessage)
                .where(ChatMessage.session_id == session.id)
                .order_by(ChatMessage.created_at.desc())
                .limit(1)
            )
        ).first()
        if last and last.role == "system" and last.content == WAITING_USER_ACK:
            await db.commit()
            return WAITING_USER_ACK
        db.add(
            ChatMessage(
                session_id=session.id,
                role="system",
                content=WAITING_USER_ACK,
            )
        )
        await db.commit()
        return WAITING_USER_ACK

    async def list_queue(
        self,
        db: AsyncSession,
        agent_user_id: str,
        *,
        view_all_active: bool = False,
    ) -> list[ChatSession]:
        waiting = list(
            (
                await db.scalars(
                    select(ChatSession)
                    .where(ChatSession.status == "waiting_human")
                    .order_by(ChatSession.handoff_requested_at.asc())
                )
            ).all()
        )
        active_stmt = (
            select(ChatSession)
            .where(ChatSession.status == "human_active")
            .order_by(ChatSession.updated_at.desc())
        )
        if not view_all_active:
            active_stmt = active_stmt.where(ChatSession.assigned_agent_id == agent_user_id)
        active = list((await db.scalars(active_stmt)).all())
        return waiting + active

    async def claim(self, db: AsyncSession, session: ChatSession, agent_user_id: str) -> ChatSession:
        locked = (
            await db.scalars(
                select(ChatSession).where(ChatSession.id == session.id).with_for_update()
            )
        ).first()
        if locked is None:
            raise HTTPException(status_code=404, detail="会话不存在。")
        if locked.status != "waiting_human":
            raise HTTPException(status_code=400, detail="该会话不在待接入队列中。")
        locked.status = "human_active"
        locked.assigned_agent_id = agent_user_id
        self.touch_session(locked)
        db.add(
            ChatMessage(
                session_id=locked.id,
                role="system",
                content="人工客服已接入，请问有什么可以帮您？",
                human_agent_id=agent_user_id,
            )
        )
        await db.commit()
        await db.refresh(locked)
        return locked

    async def human_reply(
        self,
        db: AsyncSession,
        session: ChatSession,
        agent_user_id: str,
        content: str,
    ) -> ChatMessage:
        if session.status != "human_active":
            raise HTTPException(status_code=400, detail="会话未处于人工接待状态。")
        if session.assigned_agent_id and session.assigned_agent_id != agent_user_id:
            raise HTTPException(status_code=403, detail="该会话已由其他客服接待。")
        self.touch_session(session)
        record = ChatMessage(
            session_id=session.id,
            role="human_agent",
            content=content,
            human_agent_id=agent_user_id,
        )
        db.add(record)
        await db.commit()
        await db.refresh(record)
        return record

    async def release(
        self,
        db: AsyncSession,
        session: ChatSession,
        agent_user_id: str,
        *,
        allow_any: bool = False,
    ) -> ChatSession:
        if session.status not in {"waiting_human", "human_active"}:
            raise HTTPException(status_code=400, detail="会话未处于人工模式。")
        if (
            session.status == "human_active"
            and not allow_any
            and session.assigned_agent_id
            and session.assigned_agent_id != agent_user_id
        ):
            raise HTTPException(status_code=403, detail="仅当前接待客服或管理员可结束该会话。")
        session.status = "bot"
        session.assigned_agent_id = None
        session.handoff_requested_at = None
        self.touch_session(session)
        db.add(
            ChatMessage(
                session_id=session.id,
                role="system",
                content="已结束人工接待，智能助手继续为您服务。",
            )
        )
        await db.commit()
        await db.refresh(session)
        return session
