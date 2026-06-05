# Agent 验收清单

1. 知识类问题：SSE 含 `tool_call`/`tool_result`，回答含 citations。
2. 闲聊：无知识库工具调用，仍有 `run` 记录。
3. `AGENT_ENABLED=false`：走 legacy，无 `run` 事件。
4. 管理端「Agent 运行」可打开 run 详情 timeline。
5. 工具失败或异常：出现 `error` 或 `failed` 状态。
6. **摘要**：第 1 轮写入唯一订单号，连续对话超过 `MEMORY_SUMMARY_TRIGGER_TURNS` 后仍能回答；`chat_sessions.summary` 非空。
7. 摘要阶段 SSE 出现 `phase=memory_summary` 的 `step` 事件。
