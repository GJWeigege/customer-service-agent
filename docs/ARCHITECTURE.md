# 项目架构说明

## 总体架构

```text
┌─────────────────────────────────────────────────────────────┐
│                     Frontend (React + Vite)                  │
│  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌─────────────┐ │
│  │ Contexts │  │  Hooks   │  │  Pages   │  │  API Layer  │ │
│  └────┬─────┘  └────┬─────┘  └────┬─────┘  └──────┬──────┘ │
│       └─────────────┴───────────────┴───────────────┘       │
└───────────────────────────────┬─────────────────────────────┘
                                │ REST + SSE
┌───────────────────────────────▼─────────────────────────────┐
│                   Backend (FastAPI + async SQLAlchemy)       │
│  ┌────────┐  ┌──────────┐  ┌────────┐  ┌──────┐  ┌────────┐ │
│  │  API   │→ │ Services │→ │  DB    │  │ LLM  │  │ Auth   │ │
│  └────────┘  └──────────┘  └────────┘  └──────┘  └────────┘ │
└───────────────────────────────┬─────────────────────────────┘
                                │
                    ┌───────────▼───────────┐
                    │ PostgreSQL + pgvector │
                    └───────────────────────┘
```

## 前端分层

| 层级 | 目录 | 职责 |
|------|------|------|
| 入口 | `src/main.tsx`, `App.tsx` | 挂载应用、Provider 组合 |
| 上下文 | `src/contexts/` | 全局状态：认证、Tab、错误提示 |
| 业务钩子 | `src/hooks/` | 会话、知识库、用户管理逻辑 |
| 页面 | `src/pages/` | 聊天、知识库、权限管理视图 |
| 布局 | `src/layouts/` | 主壳层（侧栏 + 内容区） |
| 组件 | `src/components/` | 可复用 UI（auth / chat / layout / ui） |
| API | `src/api/` | HTTP 与 SSE 封装，按域拆分 |
| 类型 | `src/types/` | TypeScript 类型定义 |
| 样式 | `src/styles/` | CSS 变量设计系统 + 组件/页面样式 |

### 数据流（聊天）

```text
ChatInput → useSessions.sendMessage()
         → api/chat.streamMessage() [SSE]
         → 增量更新 messages 状态
         → ChatWindow → MessageBubble
```

## 后端分层

| 层级 | 目录 | 职责 |
|------|------|------|
| 入口 | `app/main.py` | FastAPI 应用、CORS、lifespan、路由注册 |
| API | `app/api/` | HTTP 路由、请求校验、权限检查 |
| Schemas | `app/schemas/` | Pydantic 请求/响应模型 |
| Services | `app/services/` | 聊天、RAG 检索、文档导入 |
| Auth | `app/auth/` | 密码哈希、Token、RBAC 权限矩阵 |
| Core | `app/core/` | 配置、依赖注入 |
| DB | `app/db/` | ORM 模型、异步会话 |
| LLM | `app/llm/` | DashScope 客户端适配 |
| Prompts | `app/prompts/` | 系统提示词 |

### RAG 流程

```text
上传文档 → ingest_service（分块 + embedding）
        → knowledge_chunks（pgvector）

用户提问 → rag_service（向量检索 Top-K）
        → 注入 Prompt → DashScope 流式回复
        → retrieval_logs（检索审计）
```

## 权限模型（RBAC）

| 角色 | 典型权限 |
|------|----------|
| admin | 全部：聊天、会话全管理、知识库、用户管理 |
| agent | 聊天、本人会话读写 |
| viewer | 本人会话只读 |

权限通过 `require_permissions()` 依赖注入在 API 层统一校验。

## 扩展建议

- **前端**：引入 React Router 做多页面路由；状态复杂时可加 React Query 管理服务端缓存
- **后端**：Alembic 数据库迁移；标准 JWT + refresh token；服务单例 DI 减少重复实例化
- **运维**：CORS 限制具体 origin；生产环境强制配置 `AUTH_SECRET_KEY`
