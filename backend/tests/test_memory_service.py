import uuid

import pytest

from app.services.memory_service import MemoryService


class DummyLLM:
    async def chat(self, messages, model=None, tools=None, tool_choice=None):
        class Result:
            content = "用户订单号 A12345，咨询退款流程。"

        return Result()


def test_estimate_tokens():
    svc = MemoryService()
    assert svc.estimate_tokens("abcd") >= 1


@pytest.mark.asyncio
async def test_validate_user_message_length():
    svc = MemoryService()
    with pytest.raises(ValueError, match="单条消息过长"):
        svc.validate_user_message_length("x" * 10000)
