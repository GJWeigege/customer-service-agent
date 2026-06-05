from app.agent.guardrails import Guardrails, FALLBACK_NO_KNOWLEDGE


def test_knowledge_guard_no_citations_searched():
    g = Guardrails()
    out = g.apply_knowledge_guard(
        "knowledge", [], "编造的回答", knowledge_searched=True
    )
    assert out == FALLBACK_NO_KNOWLEDGE


def test_knowledge_guard_no_citations_not_searched():
    g = Guardrails()
    text = "我目前无法访问您的个人订单信息，请提供订单号。"
    assert g.apply_knowledge_guard("knowledge", [], text, knowledge_searched=False) == text


def test_knowledge_guard_ambiguous_scores():
    g = Guardrails()
    citations = [
        {"score": 0.022, "content": "a"},
        {"score": 0.021, "content": "b"},
        {"score": 0.020, "content": "c"},
    ]
    out = g.apply_knowledge_guard(
        "knowledge", citations, "基于知识的回答", knowledge_searched=True
    )
    assert out == FALLBACK_NO_KNOWLEDGE


def test_knowledge_guard_relative_rank_pass():
    g = Guardrails()
    citations = [
        {"score": 0.043239, "content": "退款申请需在签收后7天内提交"},
        {"score": 0.038945, "content": "标准快递下单后24小时内出库"},
        {"score": 0.024956, "content": "会员等级每月1日更新"},
    ]
    text = "退款需在签收后7天内申请。"
    assert (
        g.apply_knowledge_guard("knowledge", citations, text, knowledge_searched=True)
        == text
    )


def test_knowledge_guard_high_absolute_score():
    g = Guardrails()
    citations = [{"score": 0.72, "content": "退款规则"}]
    text = "根据知识库，7天内可退款。"
    assert (
        g.apply_knowledge_guard("knowledge", citations, text, knowledge_searched=True)
        == text
    )


def test_knowledge_guard_single_hit():
    g = Guardrails()
    citations = [{"score": 0.04, "content": "退款规则"}]
    text = "根据知识库，7天内可退款。"
    assert (
        g.apply_knowledge_guard("knowledge", citations, text, knowledge_searched=True)
        == text
    )


def test_knowledge_guard_below_floor():
    g = Guardrails()
    citations = [{"score": 0.005, "content": "噪声"}]
    out = g.apply_knowledge_guard(
        "knowledge", citations, "回答", knowledge_searched=True
    )
    assert out == FALLBACK_NO_KNOWLEDGE


def test_order_intent_unchanged():
    g = Guardrails()
    text = "请提供订单号以便查询。"
    assert g.apply_knowledge_guard("order", [], text, knowledge_searched=False) == text


def test_chitchat_unchanged():
    g = Guardrails()
    text = "你好！"
    assert g.apply_knowledge_guard("chitchat", [], text) == text
