from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.rag_service import RagService


class KnowledgeSearchTool:
    name = "knowledge_search"
    description = "在客服知识库中检索与用户问题相关的政策、流程与说明片段。"

    def __init__(self, rag_service: RagService) -> None:
        self.rag_service = rag_service

    def schema(self) -> dict:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string", "description": "检索 query"},
                        "top_k": {"type": "integer", "description": "返回条数，可选"},
                    },
                    "required": ["query"],
                },
            },
        }

    async def run(
        self,
        db: AsyncSession,
        arguments: dict[str, Any],
        *,
        session_id=None,
        message_id=None,
    ) -> dict:
        query = str(arguments.get("query", "")).strip()
        top_k = arguments.get("top_k")
        citations = await self.rag_service.retrieve(
            db=db,
            query=query,
            top_k=top_k,
            session_id=session_id,
            message_id=message_id,
        )
        preview = "; ".join(c["content"][:80] for c in citations[:3])
        return {"citations": citations, "output_preview": preview or "无结果"}
