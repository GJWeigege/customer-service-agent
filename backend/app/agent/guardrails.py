from app.core.config import get_settings


FALLBACK_NO_KNOWLEDGE = (
    "抱歉，我在知识库中没有找到与您问题直接相关的说明。"
    "您可以补充更多细节，或联系人工客服进一步处理。"
)

KNOWLEDGE_INTENT = "knowledge"
ORDER_INTENT = "order"


class Guardrails:
    def __init__(self) -> None:
        self.settings = get_settings()

    def citations_valid(self, citations: list[dict]) -> bool:
        if not citations:
            return False

        scores = [float(c.get("score", 0)) for c in citations]
        top = scores[0]
        if top <= 0:
            return False

        if top >= self.settings.rag_score_threshold:
            return True

        if top < self.settings.rag_score_floor:
            return False

        if len(scores) >= 2 and (top - scores[1]) >= self.settings.rag_score_min_gap:
            return True

        # 仅一条命中时，向量检索已给出唯一最佳结果
        return len(scores) == 1

    def apply_knowledge_guard(
        self,
        intent: str,
        citations: list[dict],
        content: str,
        *,
        knowledge_searched: bool = False,
    ) -> str:
        if intent != KNOWLEDGE_INTENT:
            return content
        # 未检索：保留模型回答（拒答、追问、说明能力边界均合理）
        if not knowledge_searched:
            return content
        if self.citations_valid(citations):
            return content
        return FALLBACK_NO_KNOWLEDGE
