import json
import logging
import re

from app.llm.dashscope_client import DashScopeClient

logger = logging.getLogger(__name__)
from app.prompts.router_prompt import ROUTER_SYSTEM_PROMPT

VALID_INTENTS = frozenset({"knowledge", "order", "chitchat", "unknown"})

ORDER_KEYWORDS = ("订单号", "订单", "购买时间", "下单时间", "我的订单", "查订单", "物流单号")
ORDER_ID_PATTERN = re.compile(r"\b[A-Z]\d{4,}\b", re.IGNORECASE)
KNOWLEDGE_KEYWORDS = ("退款", "退货", "物流", "发票", "政策", "怎么", "如何", "多久")


class IntentRouter:
    def __init__(self, llm_client: DashScopeClient) -> None:
        self.llm_client = llm_client

    async def route(self, user_message: str, *, use_rag: bool) -> dict:
        if not use_rag:
            return {"intent": "chitchat", "confidence": 1.0, "reason": "用户关闭知识库检索"}

        lowered = user_message.strip().lower()
        if len(lowered) <= 12 and any(k in lowered for k in ("你好", "谢谢", "再见", "嗨", "hello")):
            return {"intent": "chitchat", "confidence": 0.9, "reason": "寒暄"}

        if ORDER_ID_PATTERN.search(user_message):
            return {"intent": "order", "confidence": 0.9, "reason": "检测到订单号"}

        if any(k in user_message for k in ORDER_KEYWORDS):
            return {"intent": "order", "confidence": 0.85, "reason": "订单查询关键词"}

        try:
            result = await self.llm_client.chat(
                [
                    {"role": "system", "content": ROUTER_SYSTEM_PROMPT},
                    {"role": "user", "content": user_message},
                ],
                model=self.llm_client.settings.agent_router_model,
            )
            parsed = self._parse_json(result.content)
            if parsed:
                return parsed
        except Exception as exc:
            logger.warning("intent_router_llm_failed: %s", exc, exc_info=True)

        if any(k in user_message for k in KNOWLEDGE_KEYWORDS):
            return {"intent": "knowledge", "confidence": 0.7, "reason": "关键词启发"}
        return {"intent": "unknown", "confidence": 0.5, "reason": "默认"}

    def _parse_json(self, text: str) -> dict | None:
        if not text:
            return None
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if not match:
            return None
        try:
            data = json.loads(match.group())
            intent = data.get("intent", "unknown")
            if intent not in VALID_INTENTS:
                intent = "unknown"
            return {
                "intent": intent,
                "confidence": float(data.get("confidence", 0.5)),
                "reason": str(data.get("reason", "")),
            }
        except (json.JSONDecodeError, TypeError, ValueError):
            return None
