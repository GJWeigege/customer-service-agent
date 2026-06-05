import pytest

from app.agent.intent_router import IntentRouter


class DummyLLM:
    settings = type("S", (), {"agent_router_model": "dummy"})()


@pytest.mark.asyncio
async def test_route_order_id_pattern():
    router = IntentRouter(DummyLLM())
    result = await router.route("请查询 A12345 的状态", use_rag=True)
    assert result["intent"] == "order"


@pytest.mark.asyncio
async def test_route_order_keywords():
    router = IntentRouter(DummyLLM())
    result = await router.route("帮我查一下订单号和购买时间", use_rag=True)
    assert result["intent"] == "order"


@pytest.mark.asyncio
async def test_route_knowledge_keywords():
    router = IntentRouter(DummyLLM())
    result = await router.route("退款流程是怎样的", use_rag=True)
    assert result["intent"] == "knowledge"


@pytest.mark.asyncio
async def test_route_chitchat_short():
    router = IntentRouter(DummyLLM())
    result = await router.route("你好", use_rag=True)
    assert result["intent"] == "chitchat"


def test_parse_json_accepts_order_intent():
    router = IntentRouter(DummyLLM())
    parsed = router._parse_json(
        '{"intent":"order","confidence":0.9,"reason":"查订单"}'
    )
    assert parsed is not None
    assert parsed["intent"] == "order"
