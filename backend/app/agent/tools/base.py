from typing import Any, Protocol

from sqlalchemy.ext.asyncio import AsyncSession


class Tool(Protocol):
    name: str
    description: str

    def schema(self) -> dict: ...

    async def run(self, db: AsyncSession, arguments: dict[str, Any], **kwargs: Any) -> dict: ...
