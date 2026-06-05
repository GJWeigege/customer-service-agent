import uuid
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import HTTPException

from app.db.models import ChatSession
from app.services.handoff_service import HandoffService, WAITING_USER_ACK, assert_session_readable


def _session(status: str = "bot") -> ChatSession:
    return ChatSession(id=uuid.uuid4(), user_id="user-1", title="test", status=status)


def _db_mock() -> MagicMock:
    db = MagicMock()
    db.flush = AsyncMock()
    db.commit = AsyncMock()
    db.refresh = AsyncMock()
    return db


@pytest.mark.asyncio
async def test_request_handoff_sets_waiting():
    db = _db_mock()
    session = _session("bot")
    svc = HandoffService()

    updated = await svc.request_handoff(db, session, "需要帮助")

    assert updated.status == "waiting_human"
    assert updated.handoff_requested_at is not None
    db.add.assert_called_once()


@pytest.mark.asyncio
async def test_request_handoff_rejects_when_active():
    svc = HandoffService()
    session = _session("human_active")
    with pytest.raises(HTTPException) as exc:
        await svc.request_handoff(_db_mock(), session)
    assert exc.value.status_code == 400


@pytest.mark.asyncio
async def test_claim_transitions_to_human_active():
    db = _db_mock()
    session = _session("waiting_human")
    svc = HandoffService()

    updated = await svc.claim(db, session, "agent-1")

    assert updated.status == "human_active"
    assert updated.assigned_agent_id == "agent-1"


@pytest.mark.asyncio
async def test_release_back_to_bot_by_assigned_agent():
    db = _db_mock()
    session = _session("human_active")
    session.assigned_agent_id = "agent-1"
    svc = HandoffService()

    updated = await svc.release(db, session, "agent-1")

    assert updated.status == "bot"
    assert updated.assigned_agent_id is None


@pytest.mark.asyncio
async def test_release_rejects_other_agent():
    db = _db_mock()
    session = _session("human_active")
    session.assigned_agent_id = "agent-1"
    svc = HandoffService()

    with pytest.raises(HTTPException) as exc:
        await svc.release(db, session, "agent-2", allow_any=False)
    assert exc.value.status_code == 403


@pytest.mark.asyncio
async def test_release_allows_admin_override():
    db = _db_mock()
    session = _session("human_active")
    session.assigned_agent_id = "agent-1"
    svc = HandoffService()

    updated = await svc.release(db, session, "admin-1", allow_any=True)

    assert updated.status == "bot"


def _scalar_result(rows: list[ChatSession]) -> MagicMock:
    result = MagicMock()
    result.all.return_value = rows
    return result


@pytest.mark.asyncio
async def test_list_queue_filters_active_sessions():
    svc = HandoffService()
    db = MagicMock()
    db.scalars = AsyncMock(side_effect=[_scalar_result([_session("waiting_human")]), _scalar_result([])])
    waiting = [_session("waiting_human")]
    mine = _session("human_active")
    mine.assigned_agent_id = "agent-1"
    db.scalars = AsyncMock(side_effect=[_scalar_result(waiting), _scalar_result([mine])])

    result = await svc.list_queue(db, "agent-1", view_all_active=False)

    assert len(result) == 2
    assert db.scalars.await_count == 2


def test_assert_session_readable_for_handoff_agent():
    session = _session("waiting_human")
    session.user_id = "customer-1"
    assert_session_readable(session, "agent-1", {"session:read:own", "handoff:manage"})


def test_assert_session_readable_denies_unrelated_session():
    session = _session("bot")
    session.user_id = "customer-1"
    with pytest.raises(HTTPException) as exc:
        assert_session_readable(session, "agent-1", {"session:read:own", "handoff:manage"})
    assert exc.value.status_code == 403


@pytest.mark.asyncio
async def test_record_waiting_ack_dedup():
    db = _db_mock()
    session = _session("waiting_human")
    existing = MagicMock()
    existing.role = "system"
    existing.content = WAITING_USER_ACK
    scalars = MagicMock()
    scalars.first.return_value = existing
    db.scalars = AsyncMock(return_value=scalars)
    svc = HandoffService()

    text = await svc.record_waiting_ack(db, session)

    assert text == WAITING_USER_ACK
    db.add.assert_not_called()
