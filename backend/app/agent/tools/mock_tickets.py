"""内置演示工单数据，首次启动时写入 tickets 表。"""

MOCK_TICKETS: list[dict[str, str | None]] = [
    {
        "ticket_no": "TMOCK0001",
        "title": "蓝牙耳机左耳无声",
        "description": "订单 A12345 购买的无线蓝牙耳机，使用三天后左耳无声音。",
        "order_id": "A12345",
        "status": "open",
    },
    {
        "ticket_no": "TMOCK0002",
        "title": "智能手环退款进度咨询",
        "description": "订单 B67890 已申请退款 5 天，仍未到账，请协助跟进。",
        "order_id": "B67890",
        "status": "in_progress",
    },
    {
        "ticket_no": "TMOCK0003",
        "title": "发票开具申请",
        "description": "需要为上月企业采购订单开具增值税专用发票。",
        "order_id": None,
        "status": "open",
    },
]
