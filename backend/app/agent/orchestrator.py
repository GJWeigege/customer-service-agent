import json
import logging
import time
import uuid
from collections.abc import AsyncGenerator
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.agent.guardrails import FALLBACK_NO_KNOWLEDGE, Guardrails
from app.agent.intent_router import IntentRouter
from app.agent.tools.business import CreateTicketTool, OrderLookupTool
from app.agent.tools.knowledge import KnowledgeSearchTool
from app.agent.tools.registry import ToolRegistry
from app.core.config import get_settings
from app.core.errors import PUBLIC_ERROR_MESSAGE
from app.core.trace import get_trace_id
from app.db.models import ChatMessage, ChatSession
from app.llm.dashscope_client import DashScopeClient, StreamDone, ToolCallComplete
from app.prompts.agent_system_prompt import AGENT_SYSTEM_PROMPT
from app.prompts.customer_service_prompt import CUSTOMER_SERVICE_SYSTEM_PROMPT
from app.services.memory_service import MemoryService
from app.services.observability_service import ObservabilityService
from app.services.rag_service import RagService

logger = logging.getLogger(__name__)


class AgentOrchestrator:
    def __init__(
        self,
        llm_client: DashScopeClient,
        rag_service: RagService,
        memory_service: MemoryService | None = None,
        observability: ObservabilityService | None = None,
    ) -> None:
        self.llm_client = llm_client
        self.rag_service = rag_service
        self.settings = get_settings()
        self.memory_service = memory_service or MemoryService()
        self.observability = observability or ObservabilityService()
        self.router = IntentRouter(llm_client)
        order_tool = OrderLookupTool() if self.settings.business_tools_enabled else None
        ticket_tool = CreateTicketTool() if self.settings.business_tools_enabled else None
        self.tools = ToolRegistry(
            KnowledgeSearchTool(rag_service),
            order_tool=order_tool,
            ticket_tool=ticket_tool,
        )
        self.guardrails = Guardrails()

    def _step_event(self, phase: str, summary: str, step_index: int | None = None, detail: dict | None = None) -> dict:
        evt: dict = {"type": "step", "phase": phase, "summary": summary}
        if step_index is not None:
            evt["step_index"] = step_index
        if detail:
            evt["detail"] = detail
        return evt

    def _build_rag_context(self, retrieved: list[dict]) -> str:
        if not retrieved:
            return "\n\n知识库上下文：无可用召回结果。"
        lines = ["", "", "知识库上下文（按相关性排序）："]
        for idx, item in enumerate(retrieved, start=1):
            lines.append(f"{idx}. [score={item['score']}] {item['content']}")
        return "\n".join(lines)

    async def _fallback_legacy_stream(
        self,
        db: AsyncSession,
        *,
        session: ChatSession,
        user_record: ChatMessage,
        user_message: str,
        citations: list[dict],
        use_rag: bool,
    ) -> AsyncGenerator[tuple[str, str], None]:
        """Yields ('delta', text) or ('done_meta', model_name)."""
        if use_rag and not citations:
            citations = await self.rag_service.retrieve(
                db=db,
                query=user_message,
                session_id=session.id,
                message_id=user_record.id,
            )
        context_block = self._build_rag_context(citations) if use_rag else ""
        memory_result = await self.memory_service.build_context_messages(
            db,
            session.id,
            context_block=context_block,
            system_prompt=CUSTOMER_SERVICE_SYSTEM_PROMPT,
            exclude_message_id=user_record.id,
        )
        messages = memory_result.messages
        if not messages or messages[-1].get("content") != user_message:
            messages.append({"role": "user", "content": user_message})

        model_name = self.settings.dashscope_chat_model
        async for item in self.llm_client.chat_stream(messages):
            if isinstance(item, StreamDone):
                model_name = item.model_name
                continue
            yield ("delta", item)
        yield ("done_meta", model_name)

    async def stream_message(
        self,
        db: AsyncSession,
        *,
        session: ChatSession,
        user_record: ChatMessage,
        user_message: str,
        use_rag: bool,
    ) -> AsyncGenerator[dict, None]:
        trace_id = get_trace_id()
        start = time.perf_counter()
        run = await self.observability.create_run(
            db,
            trace_id=trace_id,
            session_id=session.id,
            user_message_id=user_record.id,
        )
        await db.commit()

        yield {"type": "run", "run_id": str(run.id), "trace_id": trace_id}

        citations: list[dict] = []
        intent_data = {"intent": "chitchat", "confidence": 1.0, "reason": ""}
        memory_dropped = 0
        memory_compacted = False
        model_name = self.settings.agent_answer_model
        prompt_tokens = None
        completion_tokens = None
        assistant_content = ""
        status = "completed"

        try:
            self.memory_service.validate_user_message_length(user_message)

            if self.settings.agent_enable_thinking_steps:
                yield self._step_event("routing", "正在识别用户意图…", run.step_count)
            route_start = time.perf_counter()
            intent_data = await self.router.route(user_message, use_rag=use_rag)
            route_latency = int((time.perf_counter() - route_start) * 1000)
            routing_step = await self.observability.append_step(
                db,
                run,
                phase="routing",
                summary=f"意图: {intent_data['intent']}",
                payload=intent_data,
                duration_ms=route_latency,
            )
            await self.observability.record_llm_call(
                db,
                run,
                purpose="router",
                model=self.settings.agent_router_model,
                prompt_tokens=None,
                completion_tokens=None,
                latency_ms=route_latency,
                step_id=routing_step.id,
            )
            await db.commit()
            if self.settings.agent_enable_thinking_steps:
                yield self._step_event(
                    "routing",
                    f"意图：{intent_data['intent']}（{intent_data.get('reason', '')}）",
                    run.step_count - 1,
                )

            include_knowledge_tool = use_rag and intent_data["intent"] in {"knowledge", "unknown"}
            include_business_tool = self.settings.business_tools_enabled and intent_data["intent"] in {
                "order",
                "unknown",
            }
            tool_schemas = self.tools.list_schemas(
                include_knowledge=include_knowledge_tool,
                include_business=include_business_tool,
            )
            answer_model = self.settings.agent_answer_model

            context_block = ""
            knowledge_searched = False
            if use_rag and intent_data["intent"] == "knowledge":
                citations = await self.rag_service.retrieve(
                    db=db,
                    query=user_message,
                    session_id=session.id,
                    message_id=user_record.id,
                )
                knowledge_searched = True
                context_block = self._build_rag_context(citations)

            memory_result = await self.memory_service.build_context_messages(
                db,
                session.id,
                context_block=context_block,
                system_prompt=AGENT_SYSTEM_PROMPT,
                exclude_message_id=user_record.id,
            )
            messages = memory_result.messages
            messages.append({"role": "user", "content": user_message})
            memory_dropped = memory_result.dropped_message_count
            memory_compacted = memory_result.memory_compacted
            if memory_compacted and self.settings.agent_enable_thinking_steps:
                yield self._step_event("memory_compact", "已压缩较早对话以适配上下文", run.step_count)

            yield {"type": "session", "session_id": str(session.id), "citations": citations}

            steps_left = self.settings.agent_max_steps
            got_answer = False

            if (
                intent_data["intent"] == "knowledge"
                and knowledge_searched
                and not self.guardrails.citations_valid(citations)
            ):
                assistant_content = FALLBACK_NO_KNOWLEDGE
                yield {"type": "delta", "content": assistant_content}
                got_answer = True

            while steps_left > 0 and not got_answer:
                steps_left -= 1
                llm_messages = list(messages)
                if tool_schemas:
                    stream = self.llm_client.chat_stream_with_tools(
                        llm_messages, tool_schemas, model=answer_model
                    )
                else:
                    stream = self.llm_client.chat_stream(llm_messages, model=answer_model)

                pending_tool_calls: list[ToolCallComplete] = []
                round_content = ""

                async for item in stream:
                    if isinstance(item, StreamDone):
                        model_name = item.model_name
                        prompt_tokens = item.prompt_tokens
                        completion_tokens = item.completion_tokens
                        await self.observability.record_llm_call(
                            db,
                            run,
                            purpose="answer",
                            model=model_name,
                            prompt_tokens=prompt_tokens,
                            completion_tokens=completion_tokens,
                            latency_ms=None,
                        )
                        continue
                    if isinstance(item, ToolCallComplete):
                        pending_tool_calls.append(item)
                        continue
                    round_content += item
                    assistant_content += item
                    yield {"type": "delta", "content": item}

                if pending_tool_calls:
                    for tc in pending_tool_calls[:1]:
                        call_id = tc.id or f"call_{uuid.uuid4().hex[:8]}"
                        if self.settings.agent_enable_thinking_steps:
                            yield {
                                "type": "tool_call",
                                "tool": tc.name,
                                "arguments": tc.arguments,
                            }
                        tool_start = time.perf_counter()
                        result = await self.tools.execute(
                            tc.name,
                            db,
                            tc.arguments,
                            session_id=session.id,
                            message_id=user_record.id,
                        )
                        if tc.name == "knowledge_search":
                            knowledge_searched = True
                            citations = result.get("citations", [])
                        await self.observability.append_step(
                            db,
                            run,
                            phase="tool_call",
                            summary=f"调用 {tc.name}",
                            payload={
                                "tool": tc.name,
                                "arguments": tc.arguments,
                                "result_preview": result.get("output_preview"),
                            },
                            duration_ms=int((time.perf_counter() - tool_start) * 1000),
                        )
                        await db.commit()
                        if self.settings.agent_enable_thinking_steps:
                            yield {
                                "type": "tool_result",
                                "tool": tc.name,
                                "citations": citations,
                                "output_preview": result.get("output_preview", ""),
                            }
                            yield {"type": "session", "session_id": str(session.id), "citations": citations}

                        messages.append(
                            {
                                "role": "assistant",
                                "content": round_content or None,
                                "tool_calls": [
                                    {
                                        "id": call_id,
                                        "type": "function",
                                        "function": {
                                            "name": tc.name,
                                            "arguments": json.dumps(tc.arguments, ensure_ascii=False),
                                        },
                                    }
                                ],
                            }
                        )
                        messages.append(
                            {
                                "role": "tool",
                                "tool_call_id": call_id,
                                "content": json.dumps(result, ensure_ascii=False),
                            }
                        )
                    continue

                if round_content.strip():
                    got_answer = True
                    break

            if not got_answer or not assistant_content.strip():
                status = "degraded"
                assistant_content = ""
                if self.settings.agent_enable_thinking_steps:
                    yield self._step_event("degraded", "Agent 步数耗尽，降级为普通检索回答", run.step_count)
                await self.observability.append_step(
                    db,
                    run,
                    phase="degraded",
                    summary="降级为 legacy RAG 单跳",
                    payload={"reuse_citations": bool(citations)},
                )
                await db.commit()
                yield {"type": "session", "session_id": str(session.id), "citations": citations}
                async for kind, payload in self._fallback_legacy_stream(
                    db,
                    session=session,
                    user_record=user_record,
                    user_message=user_message,
                    citations=citations,
                    use_rag=use_rag,
                ):
                    if kind == "delta":
                        assistant_content += payload
                        yield {"type": "delta", "content": payload}
                    else:
                        model_name = payload
                if use_rag and intent_data["intent"] == "knowledge":
                    knowledge_searched = True

            streamed_before_guard = bool(assistant_content)
            final_content = self.guardrails.apply_knowledge_guard(
                intent_data["intent"],
                citations,
                assistant_content,
                knowledge_searched=knowledge_searched,
            )
            if final_content != assistant_content:
                assistant_content = final_content
                if streamed_before_guard:
                    yield {"type": "replace", "content": assistant_content}

        except ValueError as exc:
            status = "failed"
            await self.observability.finish_run(
                db,
                run,
                status=status,
                error_message=str(exc),
                total_latency_ms=int((time.perf_counter() - start) * 1000),
            )
            await db.commit()
            yield {"type": "error", "message": PUBLIC_ERROR_MESSAGE, "trace_id": trace_id}
            return
        except Exception as exc:
            logger.exception("agent_stream_failed")
            status = "failed"
            await self.observability.finish_run(
                db,
                run,
                status=status,
                error_message=str(exc),
                total_latency_ms=int((time.perf_counter() - start) * 1000),
            )
            await db.commit()
            yield {"type": "error", "message": PUBLIC_ERROR_MESSAGE, "trace_id": trace_id}
            return

        if not assistant_content.strip():
            assistant_content = FALLBACK_NO_KNOWLEDGE

        latency_ms = int((time.perf_counter() - start) * 1000)
        session.updated_at = datetime.now(timezone.utc)
        assistant_record = ChatMessage(
            session_id=session.id,
            role="assistant",
            content=assistant_content,
            model_name=model_name,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=(prompt_tokens or 0) + (completion_tokens or 0)
            if prompt_tokens and completion_tokens
            else None,
            latency_ms=latency_ms,
            retrieved_chunks={"items": citations},
            agent_run_id=run.id,
        )
        db.add(assistant_record)
        await db.flush()
        await db.commit()

        summary_updated = False
        if self.settings.agent_enable_thinking_steps:
            yield self._step_event("memory_summary", "正在整理会话摘要…", run.step_count)
        summary_result = await self.memory_service.maybe_update_summary(db, session.id, self.llm_client)
        if summary_result.updated:
            summary_updated = True
            await self.observability.append_step(
                db,
                run,
                phase="memory_summary",
                summary="会话摘要已更新",
                payload={"summary_preview": (summary_result.summary or "")[:120]},
            )
            await db.commit()

        await self.observability.finish_run(
            db,
            run,
            status=status,
            intent=intent_data.get("intent"),
            assistant_message_id=assistant_record.id,
            total_latency_ms=latency_ms,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            model_name=model_name,
            memory_compacted=memory_compacted,
            dropped_message_count=memory_dropped,
            memory_summary_updated=summary_updated,
        )
        await db.commit()

        yield {
            "type": "done",
            "session_id": str(session.id),
            "run_id": str(run.id),
            "model_name": model_name,
            "status": status,
            "step_count": run.step_count,
            "latency_ms": latency_ms,
        }
