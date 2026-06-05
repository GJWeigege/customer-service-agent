import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class ChatSendRequest(BaseModel):
    session_id: uuid.UUID | None = None
    user_id: str | None = Field(default=None, max_length=128)
    message: str = Field(min_length=1, max_length=8000)
    use_rag: bool = True


class AgentStepSummary(BaseModel):
    phase: str
    summary: str | None
    step_index: int


class MessageItem(BaseModel):
    id: uuid.UUID
    role: str
    content: str
    created_at: datetime
    citations: list[dict] | None = None
    agent_run_id: uuid.UUID | None = None
    agent_trace_summary: str | None = None
    agent_steps: list[AgentStepSummary] | None = None
    feedback: str | None = None


class MessageFeedbackRequest(BaseModel):
    rating: str = Field(pattern="^(up|down)$")


class HandoffRequest(BaseModel):
    reason: str | None = Field(default=None, max_length=500)


class HumanReplyRequest(BaseModel):
    message: str = Field(min_length=1, max_length=8000)


class SessionSummaryItem(BaseModel):
    id: uuid.UUID
    user_id: str | None
    title: str | None
    status: str = "bot"
    assigned_agent_id: str | None = None
    created_at: datetime
    updated_at: datetime


class ChatSendResponse(BaseModel):
    session_id: uuid.UUID
    reply: str
    citations: list[dict]
    model_name: str


class SessionMessagesResponse(BaseModel):
    session_id: uuid.UUID
    messages: list[MessageItem]
    session_status: str = "bot"
    assigned_agent_id: str | None = None


class SessionListResponse(BaseModel):
    sessions: list[SessionSummaryItem]


class RenameSessionRequest(BaseModel):
    title: str = Field(min_length=1, max_length=255)
