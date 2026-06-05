"""内置演示订单数据，生产环境可替换为 HTTP 对接 CRM。"""

MOCK_ORDERS: dict[str, dict] = {
    "A12345": {
        "order_id": "A12345",
        "status": "已发货",
        "product": "无线蓝牙耳机",
        "amount": "299.00",
        "created_at": "2026-05-20",
        "logistics": "顺丰 SF1234567890，预计 6 月 6 日送达",
    },
    "B67890": {
        "order_id": "B67890",
        "status": "退款处理中",
        "product": "智能手环",
        "amount": "199.00",
        "created_at": "2026-05-28",
        "logistics": "—",
    },
}
