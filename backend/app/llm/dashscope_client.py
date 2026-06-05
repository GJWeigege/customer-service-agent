import json
from dataclasses import dataclass

from openai import AsyncOpenAI

from app.core.config import get_settings
from app.llm.tool_call_buffer import ToolCallBuffer


@dataclass
class ChatResult:
    content: str
    model_name: str
    prompt_tokens: int | None
    completion_tokens: int | None
    total_tokens: int | None
    tool_calls: list[dict] | None = None


@dataclass
class StreamDone:
    model_name: str
    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    total_tokens: int | None = None


@dataclass
class ToolCallComplete:
    id: str
    name: str
    arguments: dict


class DashScopeClient:
    def __init__(self) -> None:
        settings = get_settings()
        self.settings = settings
        if not settings.dashscope_api_key:
            raise ValueError("DASHSCOPE_API_KEY 未配置，请先在 .env 中设置。")
        self.client = AsyncOpenAI(
            api_key=settings.dashscope_api_key,
            base_url=settings.dashscope_base_url,
        )

    def _resolve_model(self, model: str | None) -> str:
        return model or self.settings.dashscope_chat_model

    async def chat(
        self,
        messages: list[dict],
        *,
        model: str | None = None,
        tools: list[dict] | None = None,
        tool_choice: str | dict | None = None,
    ) -> ChatResult:
        kwargs: dict = {
            "model": self._resolve_model(model),
            "messages": messages,
            "temperature": 0.4,
        }
        if tools:
            kwargs["tools"] = tools
            kwargs["tool_choice"] = tool_choice or "auto"

        response = await self.client.chat.completions.create(**kwargs)
        choice = response.choices[0]
        usage = response.usage
        tool_calls = None
        if choice.message.tool_calls:
            tool_calls = []
            for tc in choice.message.tool_calls:
                args = tc.function.arguments or "{}"
                try:
                    parsed = json.loads(args)
                except json.JSONDecodeError:
                    parsed = {}
                tool_calls.append(
                    {"id": tc.id, "name": tc.function.name, "arguments": parsed}
                )
        return ChatResult(
            content=choice.message.content or "",
            model_name=response.model,
            prompt_tokens=getattr(usage, "prompt_tokens", None),
            completion_tokens=getattr(usage, "completion_tokens", None),
            total_tokens=getattr(usage, "total_tokens", None),
            tool_calls=tool_calls,
        )

    async def embeddings(self, texts: list[str]) -> list[list[float]]:
        response = await self.client.embeddings.create(
            model=self.settings.dashscope_embedding_model,
            input=texts,
        )
        ordered = sorted(response.data, key=lambda item: item.index)
        return [item.embedding for item in ordered]

    async def chat_stream(self, messages: list[dict], *, model: str | None = None):
        async for item in self._stream_internal(messages, model=model, tools=None):
            yield item

    async def chat_stream_with_tools(
        self,
        messages: list[dict],
        tools: list[dict],
        *,
        model: str | None = None,
    ):
        async for item in self._stream_internal(messages, model=model, tools=tools):
            yield item

    async def _stream_internal(
        self,
        messages: list[dict],
        *,
        model: str | None = None,
        tools: list[dict] | None,
    ):
        kwargs: dict = {
            "model": self._resolve_model(model),
            "messages": messages,
            "temperature": 0.4,
            "stream": True,
            "stream_options": {"include_usage": True},
        }
        if tools:
            kwargs["tools"] = tools
            kwargs["tool_choice"] = "auto"

        stream = await self.client.chat.completions.create(**kwargs)
        final_model = self._resolve_model(model)
        prompt_tokens = None
        completion_tokens = None
        total_tokens = None
        buffer = ToolCallBuffer()

        async for chunk in stream:
            if getattr(chunk, "model", None):
                final_model = chunk.model
            if getattr(chunk, "usage", None):
                prompt_tokens = getattr(chunk.usage, "prompt_tokens", None)
                completion_tokens = getattr(chunk.usage, "completion_tokens", None)
                total_tokens = getattr(chunk.usage, "total_tokens", None)
            if not chunk.choices:
                continue
            delta = chunk.choices[0].delta
            text = getattr(delta, "content", None)
            if text:
                yield text
            buffer.ingest_delta(getattr(delta, "tool_calls", None))

        for call in buffer.complete_calls():
            try:
                parsed = json.loads(call.arguments or "{}")
            except json.JSONDecodeError:
                parsed = {}
            yield ToolCallComplete(id=call.id or "", name=call.name, arguments=parsed)

        yield StreamDone(
            model_name=final_model,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            total_tokens=total_tokens,
        )
