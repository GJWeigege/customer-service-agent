import uuid
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.agent.tools.business import CreateTicketTool, OrderLookupTool


@pytest.mark.asyncio
async def test_order_lookup_found():
    tool = OrderLookupTool()
    result = await tool.run(None, {"order_id": "A12345"})
    assert result["found"] is True
    assert result["order"]["order_id"] == "A12345"


@pytest.mark.asyncio
async def test_order_lookup_not_found():
    tool = OrderLookupTool()
    result = await tool.run(None, {"order_id": "ZZZZZZ"})
    assert result["found"] is False
    assert "未找到" in result["output_preview"]


@pytest.mark.asyncio
async def test_order_lookup_normalizes_id():
    tool = OrderLookupTool()
    result = await tool.run(None, {"order_id": "a-12345"})
    assert result["found"] is True
    assert result["order"]["order_id"] == "A12345"


def _db_mock() -> MagicMock:
    db = MagicMock()
    db.flush = AsyncMock()
    return db


@pytest.mark.asyncio
async def test_create_ticket_persists_record():
    tool = CreateTicketTool()
    db = _db_mock()
    session_id = uuid.uuid4()
    result = await tool.run(
        db,
        {"title": "退款问题", "description": "商品损坏"},
        session_id=session_id,
    )
    assert result["created"] is True
    assert result["status"] == "open"
    assert result["ticket_id"].startswith("T")
    assert "退款问题" in result["output_preview"]
    db.add.assert_called_once()
    db.flush.assert_awaited_once()
    saved = db.add.call_args.args[0]
    assert saved.title == "退款问题"
    assert saved.description == "商品损坏"
    assert saved.session_id == session_id


@pytest.mark.asyncio
async def test_create_ticket_rejects_empty_fields():
    tool = CreateTicketTool()
    result = await tool.run(_db_mock(), {"title": "", "description": "商品损坏"})
    assert result["created"] is False
