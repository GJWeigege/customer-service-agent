# Agent SSE 事件协议

## 事件类型

| type | 说明 |
|------|------|
| `run` | Agent 运行开始，`run_id`, `trace_id` |
| `session` | 会话 ID 与 `citations` |
| `step` | 执行步骤，`phase`, `summary`, `step_index` |
| `tool_call` | 工具调用，`tool`, `arguments` |
| `tool_result` | 工具结果，`tool`, `citations`, `output_preview` |
| `delta` | 回答增量 `content` |
| `replace` | Guardrail 修正后整段替换 `content` |
| `done` | 结束，`run_id`, `status`, `step_count`, `latency_ms` |
| `error` | 错误 `message`, `trace_id` |

## phase 取值

- `routing` — 意图识别
- `memory_compact` — token 窗口裁减
- `memory_summary` — 滚动摘要更新
- `tool_call` / `tool_result` — 工具执行
