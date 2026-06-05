from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.tools.business import CreateTicketTool, OrderLookupTool
from app.agent.tools.knowledge import KnowledgeSearchTool


class ToolRegistry:
    def __init__(
        self,
        knowledge_tool: KnowledgeSearchTool,
        order_tool: OrderLookupTool | None = None,
        ticket_tool: CreateTicketTool | None = None,
    ) -> None:
        self._tools: dict[str, Any] = {knowledge_tool.name: knowledge_tool}
        if order_tool:
            self._tools[order_tool.name] = order_tool
        if ticket_tool:
            self._tools[ticket_tool.name] = ticket_tool

    def list_schemas(
        self,
        *,
        include_knowledge: bool = True,
        include_business: bool = False,
    ) -> list[dict]:
        schemas: list[dict] = []
        if include_knowledge and "knowledge_search" in self._tools:
            schemas.append(self._tools["knowledge_search"].schema())
        if include_business:
            for name in ("order_lookup", "create_ticket"):
                if name in self._tools:
                    schemas.append(self._tools[name].schema())
        return schemas

    async def execute(
        self,
        name: str,
        db: AsyncSession,
        arguments: dict[str, Any],
        **kwargs: Any,
    ) -> dict:
        tool = self._tools.get(name)
        if tool is None:
            raise ValueError(f"未知工具: {name}")
        return await tool.run(db, arguments, **kwargs)
