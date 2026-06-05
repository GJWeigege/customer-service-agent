import uuid
from unittest.mock import AsyncMock, MagicMock

import pytest
from fastapi import HTTPException

from app.services.chat_service import ChatService
from app.services.rag_service import RagService


class DummyLLM:
    async def chat(self, messages):
        class Result:
            content = "测试回复"
            model_name = "dummy"
            prompt_tokens = 1
            completion_tokens = 1
            total_tokens = 2

        return Result()

    async def embeddings(self, texts):
        return [[0.0, 0.0] for _ in texts]


def test_build_context_with_results():
    llm = DummyLLM()
    rag = RagService(llm_client=llm)
    service = ChatService(llm_client=llm, rag_service=rag)
    context = service._build_context(
        [
            {"score": 0.99, "content": "退款规则：7天内可无理由退款"},
            {"score": 0.88, "content": "物流说明：普通快递2-5天"},
        ]
    )
    assert "知识库上下文" in context
    assert "退款规则" in context


@pytest.mark.asyncio
async def test_get_or_create_session_returns_404_for_missing_id():
    llm = DummyLLM()
    rag = RagService(llm_client=llm)
    service = ChatService(llm_client=llm, rag_service=rag)
    db = MagicMock()
    db.get = AsyncMock(return_value=None)

    with pytest.raises(HTTPException) as exc:
        await service._get_or_create_session(db, uuid.uuid4(), "user-1")

    assert exc.value.status_code == 404


@pytest.mark.asyncio
async def test_get_or_create_session_rejects_other_users_session():
    llm = DummyLLM()
    rag = RagService(llm_client=llm)
    service = ChatService(llm_client=llm, rag_service=rag)
    db = MagicMock()
    session_id = uuid.uuid4()
    db.get = AsyncMock(
        return_value=type("Session", (), {"user_id": "owner-1", "id": session_id})()
    )

    with pytest.raises(HTTPException) as exc:
        await service._get_or_create_session(db, session_id, "other-user")

    assert exc.value.status_code == 403


@pytest.mark.asyncio
async def test_get_or_create_session_rejects_unowned_session_with_null_user_id():
    llm = DummyLLM()
    rag = RagService(llm_client=llm)
    service = ChatService(llm_client=llm, rag_service=rag)
    db = MagicMock()
    session_id = uuid.uuid4()
    db.get = AsyncMock(
        return_value=type("Session", (), {"user_id": None, "id": session_id})()
    )

    with pytest.raises(HTTPException) as exc:
        await service._get_or_create_session(db, session_id, "user-1")

    assert exc.value.status_code == 403


@pytest.mark.asyncio
async def test_get_or_create_session_creates_when_id_is_none():
    llm = DummyLLM()
    rag = RagService(llm_client=llm)
    service = ChatService(llm_client=llm, rag_service=rag)
    db = MagicMock()
    db.add = MagicMock()
    db.flush = AsyncMock()

    session = await service._get_or_create_session(db, None, "user-1")

    assert session.user_id == "user-1"
    db.add.assert_called_once()
