import logging
import sys

from app.core.config import get_settings
from app.core.trace import get_trace_id


class TraceFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.trace_id = get_trace_id()  # type: ignore[attr-defined]
        return True


def setup_logging() -> None:
    settings = get_settings()
    handler = logging.StreamHandler(sys.stdout)
    handler.addFilter(TraceFilter())
    handler.setFormatter(
        logging.Formatter("%(asctime)s %(levelname)s [trace=%(trace_id)s] %(name)s - %(message)s")
    )
    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(settings.log_level)
