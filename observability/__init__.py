"""Observability package with structured logging and Prometheus metrics."""
from observability.logger import get_logger, current_trace_id, current_agent_name
from observability.metrics import (
    PIPELINE_LATENCY_SECONDS,
    AGENT_LATENCY_SECONDS,
    PIPELINE_REQUESTS_TOTAL,
    AGENT_CALLS_TOTAL,
    AGENT_ERRORS_TOTAL,
)
from observability.server import start_metrics_server

__all__ = [
    "get_logger",
    "current_trace_id",
    "current_agent_name",
    "PIPELINE_LATENCY_SECONDS",
    "AGENT_LATENCY_SECONDS",
    "PIPELINE_REQUESTS_TOTAL",
    "AGENT_CALLS_TOTAL",
    "AGENT_ERRORS_TOTAL",
    "start_metrics_server",
]
