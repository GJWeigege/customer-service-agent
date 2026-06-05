from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.tools.mock_tickets import MOCK_TICKETS
from app.db.models import Ticket


async def seed_mock_tickets(db: AsyncSession) -> int:
    """若 tickets 表为空，写入演示工单数据。"""
    count = await db.scalar(select(func.count()).select_from(Ticket))
    if count and count > 0:
        return 0

    for item in MOCK_TICKETS:
        db.add(
            Ticket(
                ticket_no=item["ticket_no"],
                title=item["title"],
                description=item["description"],
                order_id=item.get("order_id"),
                status=item["status"],
            )
        )
    await db.flush()
    return len(MOCK_TICKETS)
