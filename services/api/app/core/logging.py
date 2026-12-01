import contextvars
import json
import logging
import re
from datetime import UTC, datetime
from typing import Any

from app.core.config import get_settings

request_id_ctx: contextvars.ContextVar[str | None] = contextvars.ContextVar("request_id", default=None)
session_id_ctx: contextvars.ContextVar[str | None] = contextvars.ContextVar("session_id", default=None)
job_id_ctx: contextvars.ContextVar[str | None] = contextvars.ContextVar("job_id", default=None)

SENSITIVE_KEY_PATTERN = re.compile(r"(password|token|secret|authorization|cookie|api_key)", re.IGNORECASE)


def _redact_dict(data: Any) -> Any:
    if isinstance(data, dict):
        return {
            k: ("[REDACTED]" if SENSITIVE_KEY_PATTERN.search(str(k)) else _redact_dict(v))
            for k, v in data.items()
        }
    if isinstance(data, list):
        return [_redact_dict(item) for item in data]
    return data


class JsonLogFormatter(logging.Formatter):
    """Formats log records as single-line JSON with correlation IDs."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "request_id": request_id_ctx.get(),
            "session_id": session_id_ctx.get(),
            "job_id": job_id_ctx.get(),
        }
        extra_data = getattr(record, "extra_data", None)
        if isinstance(extra_data, dict):
            payload["data"] = _redact_dict(extra_data)
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


def configure_logging() -> None:
    settings = get_settings()
    root = logging.getLogger()
    root.setLevel(getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO))
    root.handlers.clear()
    handler = logging.StreamHandler()
    if settings.LOG_JSON:
        handler.setFormatter(JsonLogFormatter())
    else:
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s [%(name)s] %(message)s"))
    root.addHandler(handler)


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)
