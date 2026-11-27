"""Tests for structured logger and Prometheus metrics."""
from observability.logger import get_logger, current_trace_id, current_agent_name
from observability.metrics import PIPELINE_REQUESTS_TOTAL, AGENT_CALLS_TOTAL


def test_structured_logger():
    logger = get_logger("test_logger")
    current_trace_id.set("trace-12345")
    current_agent_name.set("intent_agent")
    logger.info("Test message for observability")
    assert current_trace_id.get() == "trace-12345"


def test_metrics_increment():
    PIPELINE_REQUESTS_TOTAL.labels(status="success").inc()
    AGENT_CALLS_TOTAL.labels(agent="intent_agent").inc()
