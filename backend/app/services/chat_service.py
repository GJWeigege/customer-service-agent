import time
import uuid
from collections.abc import AsyncGenerator
from datetime import datetime, timezone

from fastapi import HTTPException
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.orchestrator import AgentOrchestrator
from app.core.config import get_settings
from app.db.models import AgentRun, ChatMessage, ChatSession
from app.llm.dashscope_client import DashScopeClient, StreamDone
from app.prompts.customer_service_prompt import CUSTOMER_SERVICE_SYSTEM_PROMPT
from app.services.handoff_service import HUMAN_ACTIVE_ACK, HandoffService
from app.services.memory_service import MemoryService
from app.services.rag_service import RagService


class ChatService:
    def __init__(self, llm_client: DashScopeClient, rag_service: RagService) -> None:
        self.llm_client = llm_client
        self.rag_service = rag_service
        self.memory_service = MemoryService()
        self.settings = get_settings()
        self.orchestrator = AgentOrchestrator(
            llm_client=llm_client,
            rag_service=rag_service,
            memory_service=self.memory_service,
        )
        self.handoff = HandoffService()

    def _touch_session(self, session: ChatSession) -> None:
        session.updated_at = datetime.now(timezone.utc)

    async def _persist_user_message(
        self,
        db: AsyncSession,
        session: ChatSession,
        user_message: str,
    ) -> ChatMessage:
        if session.title is None:
            session.title = user_message[:40]
        self._touch_session(session)
        user_record = ChatMessage(session_id=session.id, role="user", content=user_message)
        db.add(user_record)
        self.memory_service.validate_user_message_length(user_message)
        await self.memory_service.increment_turn_count(db, session)
        await db.flush()
        return user_record

    async def send_message(
        self,
        db: AsyncSession,
        user_message: str,
        user_id: str,
        session_id: uuid.UUID | None = None,
        use_rag: bool = True,
    ) -> dict:
        session = await self._get_or_create_session(db, session_id, user_id)
        user_record = await self._persist_user_message(db, session, user_message)
        await db.commit()
        await db.refresh(session)

        handoff_reply = await self._handoff_send_reply(db, session)
        if handoff_reply is not None:
            return handoff_reply

        if self.settings.agent_enabled:
            chunks: list[str] = []
            citations: list[dict] = []
            meta: dict = {}
            async for event in self.orchestrator.stream_message(
                db=db,
                session=session,
                user_record=user_record,
                user_message=user_message,
                use_rag=use_rag,
            ):
                if event.get("type") == "delta":
                    chunks.append(event.get("content", ""))
                elif event.get("type") == "session":
                    citations = event.get("citations", [])
                elif event.get("type") == "done":
                    meta = event
                elif event.get("type") == "replace":
                    chunks = [event.get("content", "")]
                elif event.get("type") == "error":
                    raise HTTPException(status_code=400, detail=event.get("message", "请求失败"))
            if not meta.get("session_id"):
                raise HTTPException(status_code=500, detail="Agent 未完成响应，请重试。")
            self._touch_session(session)
            await db.commit()
            return {
                "session_id": uuid.UUID(meta["session_id"]),
                "reply": "".join(chunks),
                "citations": citations,
                "model_name": meta.get("model_name", ""),
            }

        retrieved: list[dict] = []
        if use_rag:
            retrieved = await self.rag_service.retrieve(
                db=db,
                query=user_message,
                session_id=session.id,
                message_id=user_record.id,
            )

        messages = await self._build_llm_messages_legacy(db, session.id, retrieved, user_message)

        start = time.perf_counter()
        llm_result = await self.llm_client.chat(messages)
        latency_ms = int((time.perf_counter() - start) * 1000)

        self._touch_session(session)
        assistant_record = ChatMessage(
            session_id=session.id,
            role="assistant",
            content=llm_result.content,
            model_name=llm_result.model_name,
            prompt_tokens=llm_result.prompt_tokens,
            completion_tokens=llm_result.completion_tokens,
            total_tokens=llm_result.total_tokens,
            latency_ms=latency_ms,
            retrieved_chunks={"items": retrieved},
        )
        db.add(assistant_record)
        await db.commit()
        await self.memory_service.maybe_update_summary(db, session.id, self.llm_client)

        return {
            "session_id": session.id,
            "reply": llm_result.content,
            "citations": retrieved,
            "model_name": llm_result.model_name,
        }

    async def _handoff_send_reply(self, db: AsyncSession, session: ChatSession) -> dict | None:
        if session.status == "human_active":
            self._touch_session(session)
            await db.commit()
            return {
                "session_id": session.id,
                "reply": HUMAN_ACTIVE_ACK,
                "citations": [],
                "model_name": "",
            }
        if session.status == "waiting_human":
            reply = await self.handoff.record_waiting_ack(db, session)
            return {
                "session_id": session.id,
                "reply": reply,
                "citations": [],
                "model_name": "",
            }
        return None

    async def list_messages(self, db: AsyncSession, session_id: uuid.UUID) -> list[ChatMessage]:
        stmt = select(ChatMessage).where(ChatMessage.session_id == session_id).order_by(ChatMessage.created_at.asc())
        return list((await db.scalars(stmt)).all())

    async def list_sessions(self, db: AsyncSession, user_id: str | None = None) -> list[ChatSession]:
        stmt = select(ChatSession).order_by(ChatSession.updated_at.desc())
        if user_id:
            stmt = stmt.where(ChatSession.user_id == user_id)
        return list((await db.scalars(stmt)).all())

    async def rename_session(self, db: AsyncSession, session_id: uuid.UUID, title: str) -> ChatSession:
        session = await db.get(ChatSession, session_id)
        if session is None:
            raise HTTPException(status_code=404, detail="会话不存在。")
        session.title = title
        self._touch_session(session)
        await db.commit()
        await db.refresh(session)
        return session

    async def delete_session(self, db: AsyncSession, session_id: uuid.UUID) -> None:
        session = await db.get(ChatSession, session_id)
        if session is None:
            raise HTTPException(status_code=404, detail="会话不存在。")
        await db.execute(delete(ChatMessage).where(ChatMessage.session_id == session_id))
        await db.execute(delete(AgentRun).where(AgentRun.session_id == session_id))
        await db.execute(delete(ChatSession).where(ChatSession.id == session_id))
        await db.commit()

    async def stream_message(
        self,
        db: AsyncSession,
        user_message: str,
        user_id: str,
        session_id: uuid.UUID | None = None,
        use_rag: bool = True,
    ) -> AsyncGenerator[dict, None]:
        session = await self._get_or_create_session(db, session_id, user_id)
        try:
            user_record = await self._persist_user_message(db, session, user_message)
        except ValueError as exc:
            yield {"type": "error", "message": str(exc)}
            return
        await db.commit()
        await db.refresh(session)

        if session.status == "human_active":
            self._touch_session(session)
            await db.commit()
            yield {
                "type": "done",
                "session_id": str(session.id),
                "status": "human_active",
                "message": HUMAN_ACTIVE_ACK,
            }
            return
        if session.status == "waiting_human":
            ack = await self.handoff.record_waiting_ack(db, session)
            yield {
                "type": "done",
                "session_id": str(session.id),
                "status": "waiting_human",
                "message": ack,
            }
            return

        if self.settings.agent_enabled:
            async for event in self.orchestrator.stream_message(
                db=db,
                session=session,
                user_record=user_record,
                user_message=user_message,
                use_rag=use_rag,
            ):
                yield event
            self._touch_session(session)
            await db.commit()
            return

        retrieved: list[dict] = []
        if use_rag:
            retrieved = await self.rag_service.retrieve(
                db=db,
                query=user_message,
                session_id=session.id,
                message_id=user_record.id,
            )
        messages = await self._build_llm_messages_legacy(db, session.id, retrieved, user_message)
        yield {"type": "session", "session_id": str(session.id), "citations": retrieved}

        start = time.perf_counter()
        assistant_content = ""
        model_name = self.settings.dashscope_chat_model
        prompt_tokens = None
        completion_tokens = None
        total_tokens = None

        async for item in self.llm_client.chat_stream(messages):
            if isinstance(item, StreamDone):
                model_name = item.model_name
                prompt_tokens = item.prompt_tokens
                completion_tokens = item.completion_tokens
                total_tokens = item.total_tokens
                continue
            assistant_content += item
            yield {"type": "delta", "content": item}

        latency_ms = int((time.perf_counter() - start) * 1000)
        self._touch_session(session)
        db.add(
            ChatMessage(
                session_id=session.id,
                role="assistant",
                content=assistant_content,
                model_name=model_name,
                prompt_tokens=prompt_tokens,
                completion_tokens=completion_tokens,
                total_tokens=total_tokens,
                latency_ms=latency_ms,
                retrieved_chunks={"items": retrieved},
            )
        )
        await db.commit()
        await self.memory_service.maybe_update_summary(db, session.id, self.llm_client)
        yield {
            "type": "done",
            "session_id": str(session.id),
            "model_name": model_name,
            "status": "completed",
        }

    async def _get_or_create_session(
        self,
        db: AsyncSession,
        session_id: uuid.UUID | None,
        user_id: str | None,
    ) -> ChatSession:
        if session_id:
            session = await db.get(ChatSession, session_id)
            if session is None:
                raise HTTPException(status_code=404, detail="会话不存在。")
            if session.user_id and session.user_id != user_id:
                raise HTTPException(status_code=403, detail="无权访问其他用户会话。")
            return session
        session = ChatSession(user_id=user_id)
        db.add(session)
        await db.flush()
        return session

    async def _build_llm_messages_legacy(
        self,
        db: AsyncSession,
        session_id: uuid.UUID,
        retrieved: list[dict],
        current_user_message: str,
    ) -> list[dict]:
        context_block = self._build_context(retrieved)
        memory_result = await self.memory_service.build_context_messages(
            db,
            session_id,
            context_block=context_block,
            system_prompt=CUSTOMER_SERVICE_SYSTEM_PROMPT,
        )
        messages = memory_result.messages
        if not messages or messages[-1].get("content") != current_user_message:
            messages.append({"role": "user", "content": current_user_message})
        return messages

    def _build_context(self, retrieved: list[dict]) -> str:
        if not retrieved:
            return "\n\n知识库上下文：无可用召回结果。"
        lines = ["", "", "知识库上下文（按相关性排序）："]
        for idx, item in enumerate(retrieved, start=1):
            lines.append(f"{idx}. [score={item['score']}] {item['content']}")
        return "\n".join(lines)
