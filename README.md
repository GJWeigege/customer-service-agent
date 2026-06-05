# Customer Service Agent (运营级 MVP)

一个面向中文客服场景的全栈项目模板，已支持：
- 多轮会话存储（PostgreSQL）
- RAG 检索增强（pgvector）
- 登录鉴权 + RBAC 权限管理
- SSE 流式输出（含 Agent 步骤事件）
- Agent 编排（意图路由 → 知识库工具 → ReAct 回答）
- **混合 RAG**（向量 + 关键词 ILIKE，RRF 融合）
- **业务工具**（订单查询 `order_lookup`、工单创建 `create_ticket`，演示数据 A12345/B67890）
- **人工接管**（转人工队列、客服接入/回复/释放）
- **消息反馈**（👍/👎 评价助手回复）
- 会话 Memory（滑动窗口 + token 兜底 + **滚动摘要必做**）
- 运营可观测（Agent 运行回放、`/observability/runs`）
- 会话重命名/删除
- 知识库管理页（文档列表 + 重建索引）
- 管理员权限控制（知识导入/重建索引/用户权限管理）

## 1. 项目结构

```text
backend/
  app/
    api/                 # auth/chat/knowledge 路由
    auth/                # 权限矩阵与 token 安全逻辑
    core/                # 配置与依赖注入
    db/                  # ORM 模型与数据库会话
    llm/                 # DashScope 客户端（含流式）
    prompts/             # 客服人设 Prompt
    schemas/             # 请求/响应模型
    services/            # 聊天、RAG、导入服务
  tests/
frontend/
  src/
    api/                 # HTTP 客户端（auth / chat / knowledge）
    components/          # UI 组件（ui / layout / chat / auth）
    contexts/            # 全局状态（认证、应用）
    hooks/               # 业务逻辑 Hook
    layouts/             # 应用壳布局
    pages/               # 页面（聊天 / 知识库 / 用户权限）
    styles/              # CSS 设计系统
    types/               # TypeScript 类型
docs/
  ARCHITECTURE.md        # 架构说明文档
docker-compose.yml       # PostgreSQL + pgvector（国内镜像）
```

详细架构说明见 [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)。

## 2. 环境准备

### 2.1 启动数据库（国内镜像）

```bash
docker compose up -d
```

本项目默认使用 `m.daocloud.io/docker.io/pgvector/pgvector:pg16`，避免直接访问 Docker Hub 导致拉取失败。

### 2.2 安装后端依赖

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

在 `backend/.env` 中至少填写：
- `DASHSCOPE_API_KEY`
- `AUTH_SECRET_KEY`（生产环境请替换为强随机值，长度 ≥ 32）

生产部署时还需设置：
- `APP_ENV=production`（非 `dev`/`test` 时启用密钥与 CORS 校验）
- `CORS_ORIGINS`：前端实际访问域名，逗号分隔（如 `https://cs.example.com`）
- `MAX_UPLOAD_BYTES`、`DB_POOL_SIZE`、`DB_MAX_OVERFLOW` 可按流量调整

### 2.3 安装前端依赖

```bash
cd frontend
copy .env.example .env
npm install
```

## 3. 启动服务

### 3.1 后端

```bash
cd backend
.\.venv\Scripts\Activate.ps1

uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

后端文档：`http://localhost:8000/docs`

### 3.2 前端

```bash
cd frontend
npm run dev
```

前端页面：`http://localhost:5173`

## 4. 首次使用流程（管理员初始化）

1) 进入前端登录页。  
2) 选择“初始化管理员”。  
3) 输入管理员用户名和密码并提交。  
4) 初始化成功后自动登录。  

说明：`/auth/bootstrap` 只能在系统没有任何用户时调用一次。

## 5. 权限体系（RBAC）

内置角色：
- `admin`：聊天、会话全管理、知识库管理、用户权限管理
- `agent`：聊天、仅本人会话读写
- `viewer`：仅本人会话读取

关键权限：
- `chat:send`
- `session:read:own` / `session:read:all`
- `session:manage:own` / `session:manage:all`
- `knowledge:write` / `knowledge:reindex`
- `user:manage`
- `handoff:manage`（客服接入/回复）
- `feedback:write`（消息评价）
- `observability:read`（Agent 运行观测）

其中知识库导入与重建索引由管理员权限控制。

## 6. 核心接口

### Auth
- `POST /auth/bootstrap`：初始化管理员
- `POST /auth/login`：登录获取 token
- `GET /auth/me`：获取当前用户
- `GET /auth/permissions`：查看角色权限矩阵
- `GET /auth/users`：用户列表（管理员）
- `POST /auth/users`：创建用户（管理员）
- `PATCH /auth/users/{user_id}`：修改角色/启停用/自定义权限（管理员）

### Chat
- `POST /chat/send`：普通非流式聊天
- `POST /chat/stream`：SSE 流式聊天
- `GET /chat/sessions`：会话列表
- `GET /chat/sessions/{session_id}/messages`：会话消息
- `PATCH /chat/sessions/{session_id}`：会话重命名
- `DELETE /chat/sessions/{session_id}`：会话删除
- `POST /chat/sessions/{session_id}/handoff`：请求转人工
- `GET /chat/handoff/queue`：人工接待队列（客服）
- `POST /chat/sessions/{session_id}/claim`：接入会话（客服）
- `POST /chat/sessions/{session_id}/human-reply`：人工回复（客服）
- `POST /chat/sessions/{session_id}/release`：结束人工接待（客服）
- `POST /chat/messages/{message_id}/feedback`：消息反馈（`up` / `down`）

### Knowledge
- `POST /knowledge/upload`：导入文档（管理员）
- `GET /knowledge/documents`：文档列表（管理员）
- `POST /knowledge/documents/{document_id}/reindex`：重建索引（管理员）

### Observability（管理员）
- `GET /observability/runs`：Agent 运行列表
- `GET /observability/runs/{run_id}`：运行详情（含 timeline）
- `GET /observability/metrics/agent-summary`：运行指标摘要（`p95_latency_ms` 仅统计延迟非空的运行）

### 环境变量（Agent / Memory）

- `AGENT_ENABLED`：是否启用 Agent 编排（默认 `true`）
- `AGENT_MAX_STEPS`：ReAct 最大步数
- `MEMORY_MAX_TURNS` / `MEMORY_MAX_PROMPT_TOKENS`：对话上下文窗口
- `MEMORY_SUMMARY_TRIGGER_TURNS`：超过该轮数后每轮更新 `chat_sessions.summary`
- `RAG_HYBRID_ENABLED` / `RAG_KEYWORD_TOP_K`：混合检索开关与关键词候选数
- `BUSINESS_TOOLS_ENABLED`：是否注册订单/工单业务工具

详见 [docs/AGENT_SSE.md](docs/AGENT_SSE.md)、[docs/AGENT_ACCEPTANCE.md](docs/AGENT_ACCEPTANCE.md)。

**说明**：若管理员账号创建于本功能之前，需在「权限管理」中为角色 `admin` 勾选或同步 `observability:read` 权限后，才能看到「Agent 运行」页。

## 7. 验证命令

```bash
cd backend
python -m pytest tests/ -q
python -m compileall app

cd ../frontend
npm run lint
npm run build
```
