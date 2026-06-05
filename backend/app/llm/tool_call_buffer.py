from dataclasses import dataclass, field


@dataclass
class ToolCallState:
    id: str = ""
    name: str = ""
    arguments: str = ""


class ToolCallBuffer:
    def __init__(self) -> None:
        self._calls: dict[int, ToolCallState] = {}

    def ingest_delta(self, tool_calls: list | None) -> None:
        if not tool_calls:
            return
        for item in tool_calls:
            index = getattr(item, "index", 0) or 0
            state = self._calls.setdefault(index, ToolCallState())
            if getattr(item, "id", None):
                state.id = item.id
            fn = getattr(item, "function", None)
            if fn is None:
                continue
            if getattr(fn, "name", None):
                state.name = fn.name
            if getattr(fn, "arguments", None):
                state.arguments += fn.arguments

    def complete_calls(self) -> list[ToolCallState]:
        return [self._calls[i] for i in sorted(self._calls.keys()) if self._calls[i].name]

    def reset(self) -> None:
        self._calls.clear()
