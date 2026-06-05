import re
import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.tools.mock_orders import MOCK_ORDERS
from app.db.models import Ticket


class OrderLookupTool:
    name = "order_lookup"
    description = "根据订单号查询订单状态、商品、金额、物流等信息。"

    def schema(self) -> dict:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": {
                    "type": "object",
                    "properties": {
                        "order_id": {"type": "string", "description": "订单号，如 A12345"},
                    },
                    "required": ["order_id"],
                },
            },
        }

    async def run(self, db: AsyncSession, arguments: dict[str, Any], **kwargs: Any) -> dict:
        raw = str(arguments.get("order_id", "")).strip().upper()
        order_id = re.sub(r"[^A-Z0-9]", "", raw)
        order = MOCK_ORDERS.get(order_id)
        if order is None:
            return {
                "found": False,
                "order_id": order_id,
                "output_preview": f"未找到订单 {order_id}",
                "message": "系统中未查到该订单，请核对订单号。",
            }
        preview = f"{order['order_id']} {order['status']} {order['product']}"
        return {"found": True, "order": order, "output_preview": preview}


class CreateTicketTool:
    name = "create_ticket"
    description = "创建客服工单，用于投诉、异常售后等需人工跟进的问题。"

    def schema(self) -> dict:
        return {
            "type": "function",
            "function": {
                "name": self.name,
                "description": self.description,
                "parameters": {
                    "type": "object",
                    "properties": {
                        "title": {"type": "string", "description": "工单标题"},
                        "description": {"type": "string", "description": "问题描述"},
                        "order_id": {"type": "string", "description": "关联订单号，可选"},
                    },
                    "required": ["title", "description"],
                },
            },
        }

    async def run(self, db: AsyncSession, arguments: dict[str, Any], **kwargs: Any) -> dict:
        title = str(arguments.get("title", "")).strip()
        description = str(arguments.get("description", "")).strip()
        if not title or not description:
            return {
                "created": False,
                "message": "工单标题和描述不能为空。",
                "output_preview": "创建工单失败：缺少标题或描述",
            }

        raw_order_id = arguments.get("order_id")
        order_id = str(raw_order_id).strip().upper() if raw_order_id else None
        session_id = kwargs.get("session_id")

        ticket_no = f"T{uuid.uuid4().hex[:8].upper()}"
        record = Ticket(
            ticket_no=ticket_no,
            title=title,
            description=description,
            order_id=order_id,
            status="open",
            session_id=session_id,
        )
        db.add(record)
        await db.flush()

        return {
            "created": True,
            "ticket_id": ticket_no,
            "status": record.status,
            "title": record.title,
            "description": record.description,
            "order_id": record.order_id,
            "output_preview": f"工单 {ticket_no} 已创建：{title}",
            "message": f"已为您创建工单 {ticket_no}，客服将在 24 小时内跟进。",
        }
