import logging
import uuid
from functools import lru_cache
from json import dumps

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.deps import get_current_user, get_db, get_user_permissions, require_permissions
from app.core.errors import PUBLIC_ERROR_MESSAGE
from app.core.rate_limit import STREAM_RATE, enforce_rate_limit, enforce_user_rate_limit
from app.db.session import AsyncSessionLocal
from app.db.models import AgentRun, AgentStep, ChatMessage, ChatSession
from app.llm.dashscope_client import DashScopeClient
from sqlalchemy import select

from app.schemas.chat import (
    AgentStepSummary,
    ChatSendRequest,
    ChatSendResponse,
    HandoffRequest,
    HumanReplyRequest,
    MessageFeedbackRequest,
    MessageItem,
    RenameSessionRequest,
    SessionListResponse,
    SessionMessagesResponse,
    SessionSummaryItem,
)
from app.services.handoff_service import HandoffService, assert_session_readable
from app.services.chat_service import ChatService
from app.services.rag_service import RagService
from app.db.models import User


router = APIRouter(prefix="/chat", tags=["chat"])
logger = logging.getLogger(__name__)


@lru_cache
def get_chat_service() -> ChatService:
    llm_client = DashScopeClient()
    rag_service = RagService(llm_client=llm_client)
    return ChatService(llm_client=llm_client, rag_service=rag_service)


def _require_chat_service() -> ChatService:
    try:
        return get_chat_service()
    except ValueError as exc:
        logger.exception("chat_service_init_failed")
        raise HTTPException(status_code=500, detail=PUBLIC_ERROR_MESSAGE) from exc


def _enforce_chat_rate_limit(http_request: Request, user: User) -> None:
    enforce_rate_limit(http_request, STREAM_RATE, scope="chat_send")
    enforce_user_rate_limit(str(user.id), STREAM_RATE, scope="chat_send")


@router.post("/send", response_model=ChatSendResponse)
async def send_chat(
    request: ChatSendRequest,
    http_request: Request,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_permissions("chat:send")),
) -> ChatSendResponse:
    _enforce_chat_rate_limit(http_request, user)
    service = _require_chat_service()
    result = await service.send_message(
        db=db,
        user_message=request.message,
        session_id=request.session_id,
        user_id=str(user.id),
        use_rag=request.use_rag,
    )
    return ChatSendResponse(**result)


@router.get("/sessions/{session_id}/messages", response_model=SessionMessagesResponse)
async def list_session_messages(
    session_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> SessionMessagesResponse:
    service = _require_chat_service()
    session = await db.get(ChatSession, session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="会话不存在。")
    permissions = get_user_permissions(user)
    assert_session_readable(session, str(user.id), permissions)
    messages = await service.list_messages(db=db, session_id=session_id)
    run_ids = [m.agent_run_id for m in messages if m.agent_run_id]
    runs_by_id: dict[uuid.UUID, AgentRun] = {}
    steps_by_run: dict[uuid.UUID, list[AgentStep]] = {}
    if run_ids:
        runs = list((await db.scalars(select(AgentRun).where(AgentRun.id.in_(run_ids)))).all())
        runs_by_id = {r.id: r for r in runs}
        steps = list(
            (
                await db.scalars(
                    select(AgentStep)
                    .where(AgentStep.run_id.in_(run_ids))
                    .order_by(AgentStep.step_index.asc())
                )
            ).all()
        )
        for step in steps:
            steps_by_run.setdefault(step.run_id, []).append(step)

    items: list[MessageItem] = []
    for item in messages:
        citations = None
        if item.retrieved_chunks and isinstance(item.retrieved_chunks, dict):
            citations = item.retrieved_chunks.get("items")
        trace_summary = None
        agent_steps = None
        if item.agent_run_id:
            run = runs_by_id.get(item.agent_run_id)
            if run:
                trace_summary = f"{run.intent or 'agent'} · {run.step_count} 步 · {run.total_latency_ms or 0}ms"
            run_steps = steps_by_run.get(item.agent_run_id, [])
            if run_steps:
                agent_steps = [
                    AgentStepSummary(phase=s.phase, summary=s.summary, step_index=s.step_index)
                    for s in run_steps
                ]
        items.append(
            MessageItem(
                id=item.id,
                role=item.role,
                content=item.content,
                created_at=item.created_at,
                citations=citations,
                agent_run_id=item.agent_run_id,
                agent_trace_summary=trace_summary,
                agent_steps=agent_steps,
                feedback=item.feedback,
            )
        )
    return SessionMessagesResponse(
        session_id=session_id,
        messages=items,
        session_status=session.status or "bot",
        assigned_agent_id=session.assigned_agent_id,
    )


@router.get("/sessions", response_model=SessionListResponse)
async def list_sessions(
    user_id: str | None = None,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> SessionListResponse:
    service = _require_chat_service()
    permissions = get_user_permissions(user)
    if "session:read:all" not in permissions and "session:read:own" not in permissions:
        raise HTTPException(status_code=403, detail="无权读取会话。")
    filter_user = user_id
    if "session:read:all" not in permissions:
        filter_user = str(user.id)
    sessions = await service.list_sessions(db=db, user_id=filter_user)
    return SessionListResponse(
        sessions=[
            SessionSummaryItem(
                id=s.id,
                user_id=s.user_id,
                title=s.title,
                status=s.status or "bot",
                assigned_agent_id=s.assigned_agent_id,
                created_at=s.created_at,
                updated_at=s.updated_at,
            )
            for s in sessions
        ]
    )


@router.patch("/sessions/{session_id}", response_model=SessionSummaryItem)
async def rename_session(
    session_id: uuid.UUID,
    request: RenameSessionRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> SessionSummaryItem:
    permissions = get_user_permissions(user)
    session = await db.get(ChatSession, session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="会话不存在。")
    if "session:manage:all" not in permissions and "session:manage:own" not in permissions:
        raise HTTPException(status_code=403, detail="无权管理会话。")
    if "session:manage:all" not in permissions and session.user_id != str(user.id):
        raise HTTPException(status_code=403, detail="无权重命名该会话。")
    service = _require_chat_service()
    updated = await service.rename_session(db=db, session_id=session_id, title=request.title)
    return SessionSummaryItem(
        id=updated.id,
        user_id=updated.user_id,
        title=updated.title,
        status=updated.status or "bot",
        assigned_agent_id=updated.assigned_agent_id,
        created_at=updated.created_at,
        updated_at=updated.updated_at,
    )


@router.delete("/sessions/{session_id}")
async def delete_session(
    session_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    permissions = get_user_permissions(user)
    session = await db.get(ChatSession, session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="会话不存在。")
    if "session:manage:all" not in permissions and "session:manage:own" not in permissions:
        raise HTTPException(status_code=403, detail="无权管理会话。")
    if "session:manage:all" not in permissions and session.user_id != str(user.id):
        raise HTTPException(status_code=403, detail="无权删除该会话。")
    service = _require_chat_service()
    await service.delete_session(db=db, session_id=session_id)
    return {"ok": True}


@router.post("/stream")
async def stream_chat(
    request: ChatSendRequest,
    http_request: Request,
    user: User = Depends(require_permissions("chat:send")),
):
    _enforce_chat_rate_limit(http_request, user)
    service = _require_chat_service()

    async def event_generator():
        async with AsyncSessionLocal() as db:
            try:
                async for event in service.stream_message(
                    db=db,
                    user_message=request.message,
                    user_id=str(user.id),
                    session_id=request.session_id,
                    use_rag=request.use_rag,
                ):
                    yield f"data: {dumps(event, ensure_ascii=False)}\n\n"
            except HTTPException as exc:
                detail = exc.detail if isinstance(exc.detail, str) else PUBLIC_ERROR_MESSAGE
                yield f"data: {dumps({'type': 'error', 'message': detail}, ensure_ascii=False)}\n\n"
            except Exception:
                logger.exception("stream_chat_failed user_id=%s", user.id)
                yield f"data: {dumps({'type': 'error', 'message': PUBLIC_ERROR_MESSAGE}, ensure_ascii=False)}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.post("/sessions/{session_id}/handoff", response_model=SessionSummaryItem)
async def request_handoff(
    session_id: uuid.UUID,
    request: HandoffRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_permissions("chat:send")),
) -> SessionSummaryItem:
    session = await db.get(ChatSession, session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="会话不存在。")
    permissions = get_user_permissions(user)
    if "session:manage:all" not in permissions and "session:manage:own" not in permissions:
        raise HTTPException(status_code=403, detail="无权管理会话。")
    if "session:manage:all" not in permissions and session.user_id != str(user.id):
        raise HTTPException(status_code=403, detail="无权操作该会话。")
    handoff = HandoffService()
    updated = await handoff.request_handoff(db, session, request.reason)
    return SessionSummaryItem(
        id=updated.id,
        user_id=updated.user_id,
        title=updated.title,
        status=updated.status,
        assigned_agent_id=updated.assigned_agent_id,
        created_at=updated.created_at,
        updated_at=updated.updated_at,
    )


@router.get("/handoff/queue", response_model=SessionListResponse)
async def handoff_queue(
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_permissions("handoff:manage")),
) -> SessionListResponse:
    handoff = HandoffService()
    permissions = get_user_permissions(user)
    view_all = "session:read:all" in permissions
    sessions = await handoff.list_queue(db, str(user.id), view_all_active=view_all)
    return SessionListResponse(
        sessions=[
            SessionSummaryItem(
                id=s.id,
                user_id=s.user_id,
                title=s.title,
                status=s.status,
                assigned_agent_id=s.assigned_agent_id,
                created_at=s.created_at,
                updated_at=s.updated_at,
            )
            for s in sessions
        ]
    )


@router.post("/sessions/{session_id}/claim", response_model=SessionSummaryItem)
async def claim_handoff(
    session_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_permissions("handoff:manage")),
) -> SessionSummaryItem:
    session = await db.get(ChatSession, session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="会话不存在。")
    handoff = HandoffService()
    updated = await handoff.claim(db, session, str(user.id))
    return SessionSummaryItem(
        id=updated.id,
        user_id=updated.user_id,
        title=updated.title,
        status=updated.status,
        assigned_agent_id=updated.assigned_agent_id,
        created_at=updated.created_at,
        updated_at=updated.updated_at,
    )


@router.post("/sessions/{session_id}/human-reply", response_model=MessageItem)
async def human_reply(
    session_id: uuid.UUID,
    request: HumanReplyRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_permissions("handoff:manage")),
) -> MessageItem:
    session = await db.get(ChatSession, session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="会话不存在。")
    handoff = HandoffService()
    record = await handoff.human_reply(db, session, str(user.id), request.message)
    return MessageItem(
        id=record.id,
        role=record.role,
        content=record.content,
        created_at=record.created_at,
    )


@router.post("/sessions/{session_id}/release", response_model=SessionSummaryItem)
async def release_handoff(
    session_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_permissions("handoff:manage")),
) -> SessionSummaryItem:
    session = await db.get(ChatSession, session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="会话不存在。")
    handoff = HandoffService()
    permissions = get_user_permissions(user)
    view_all = "session:read:all" in permissions
    updated = await handoff.release(db, session, str(user.id), allow_any=view_all)
    return SessionSummaryItem(
        id=updated.id,
        user_id=updated.user_id,
        title=updated.title,
        status=updated.status,
        assigned_agent_id=updated.assigned_agent_id,
        created_at=updated.created_at,
        updated_at=updated.updated_at,
    )


@router.post("/messages/{message_id}/feedback")
async def message_feedback(
    message_id: uuid.UUID,
    request: MessageFeedbackRequest,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(require_permissions("feedback:write")),
) -> dict:
    record = await db.get(ChatMessage, message_id)
    if record is None:
        raise HTTPException(status_code=404, detail="消息不存在。")
    session = await db.get(ChatSession, record.session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="会话不存在。")
    permissions = get_user_permissions(user)
    if "session:read:all" not in permissions and session.user_id != str(user.id):
        raise HTTPException(status_code=403, detail="无权反馈该消息。")
    if record.role not in ("assistant", "human_agent"):
        raise HTTPException(status_code=400, detail="只能对客服回复进行评价。")
    record.feedback = request.rating
    await db.commit()
    return {"ok": True, "message_id": str(message_id), "rating": request.rating}
