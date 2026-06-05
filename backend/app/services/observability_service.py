import uuid
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import AgentRun, AgentStep, LlmCall


class ObservabilityService:
    async def create_run(
        self,
        db: AsyncSession,
        *,
        trace_id: str,
        session_id: uuid.UUID,
        user_message_id: uuid.UUID | None = None,
    ) -> AgentRun:
        run = AgentRun(
            trace_id=trace_id,
            session_id=session_id,
            user_message_id=user_message_id,
            status="running",
        )
        db.add(run)
        await db.flush()
        return run

    async def append_step(
        self,
        db: AsyncSession,
        run: AgentRun,
        *,
        phase: str,
        summary: str | None = None,
        payload: dict | None = None,
        duration_ms: int | None = None,
        status: str = "ok",
    ) -> AgentStep:
        step = AgentStep(
            run_id=run.id,
            step_index=run.step_count,
            phase=phase,
            summary=summary,
            payload=payload,
            duration_ms=duration_ms,
            status=status,
        )
        run.step_count += 1
        db.add(step)
        await db.flush()
        return step

    async def record_llm_call(
        self,
        db: AsyncSession,
        run: AgentRun,
        *,
        purpose: str,
        model: str,
        prompt_tokens: int | None,
        completion_tokens: int | None,
        latency_ms: int | None,
        step_id: uuid.UUID | None = None,
    ) -> LlmCall:
        record = LlmCall(
            run_id=run.id,
            step_id=step_id,
            purpose=purpose,
            model=model,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            latency_ms=latency_ms,
        )
        db.add(record)
        await db.flush()
        return record

    async def finish_run(
        self,
        db: AsyncSession,
        run: AgentRun,
        *,
        status: str,
        intent: str | None = None,
        assistant_message_id: uuid.UUID | None = None,
        total_latency_ms: int | None = None,
        error_message: str | None = None,
        prompt_tokens: int | None = None,
        completion_tokens: int | None = None,
        model_name: str | None = None,
        memory_compacted: bool = False,
        dropped_message_count: int = 0,
        memory_summary_updated: bool = False,
    ) -> AgentRun:
        run.status = status
        run.intent = intent
        run.assistant_message_id = assistant_message_id
        run.total_latency_ms = total_latency_ms
        run.error_message = error_message
        run.prompt_tokens = prompt_tokens
        run.completion_tokens = completion_tokens
        run.model_name = model_name
        run.memory_compacted = memory_compacted
        run.dropped_message_count = dropped_message_count
        run.memory_summary_updated = memory_summary_updated
        run.finished_at = datetime.now(timezone.utc)
        await db.flush()
        return run
