"""Structured JSON logger with contextvars for trace IDs and agent tags."""
import contextvars
import json
import logging
import sys
from datetime import datetime
from config import settings

current_trace_id: contextvars.ContextVar[str] = contextvars.ContextVar("current_trace_id", default="no-trace-id")
current_agent_name: contextvars.ContextVar[str] = contextvars.ContextVar("current_agent_name", default="pipeline")


class StructuredJsonFormatter(logging.Formatter):
    """Outputs log events in structured JSON format with tracing metadata."""

    def format(self, record: logging.LogRecord) -> str:
        log_data = {
            "timestamp": datetime.now().strftime("%Y-%m-%dT%H:%M:%S%z"),
            "level": record.levelname,
            "logger": record.name,
            "trace_id": current_trace_id.get(),
            "agent": current_agent_name.get(),
            "message": record.getMessage(),
        }
        if record.exc_info:
            log_data["exception"] = self.formatException(record.exc_info)
        return json.dumps(log_data)


def get_logger(name: str = "agentic_retail") -> logging.Logger:
    """Returns a structured logger configured for stdout."""
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(StructuredJsonFormatter())
        logger.addHandler(handler)
        log_level = getattr(logging, settings.log_level.upper(), logging.INFO)
        logger.setLevel(log_level)
        logger.propagate = False
    return logger
