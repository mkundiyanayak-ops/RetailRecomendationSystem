"""Prometheus metric definitions for latency, throughput, token counts, and accuracy.
Gracefully falls back to zero-overhead no-op metrics if Prometheus is absent or disabled.
"""
try:
    from prometheus_client import Counter, Gauge, Histogram
    HAS_PROMETHEUS = True
except ImportError:
    HAS_PROMETHEUS = False


class _NoOpMetric:
    """Safe fallback metric with zero overhead if prometheus_client is not installed."""

    def labels(self, *args, **kwargs):
        return self

    def inc(self, amount: float = 1):
        pass

    def dec(self, amount: float = 1):
        pass

    def set(self, value: float):
        pass

    def observe(self, amount: float):
        pass


if HAS_PROMETHEUS:
    # Latency histograms
    PIPELINE_LATENCY_SECONDS = Histogram(
        "pipeline_execution_latency_seconds",
        "Total execution time of the end-to-end 5-agent pipeline",
        buckets=[0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0, 30.0],
    )

    AGENT_LATENCY_SECONDS = Histogram(
        "agent_execution_latency_seconds",
        "Latency per individual agent in seconds",
        ["agent"],
        buckets=[0.01, 0.05, 0.1, 0.25, 0.5, 1.0, 2.0, 5.0],
    )

    # Request & Error Counters
    PIPELINE_REQUESTS_TOTAL = Counter(
        "pipeline_requests_total",
        "Total number of recommendation requests processed",
        ["status"],
    )

    AGENT_CALLS_TOTAL = Counter(
        "agent_calls_total",
        "Total number of invocations per agent",
        ["agent"],
    )

    AGENT_ERRORS_TOTAL = Counter(
        "agent_errors_total",
        "Total number of errors encountered per agent",
        ["agent"],
    )

    # LLM Tokens
    LLM_TOKENS_TOTAL = Counter(
        "llm_tokens_total",
        "Total prompt and completion tokens used by LLM clients",
        ["provider", "type"],
    )

    # Catalog gauges
    CATALOG_PRODUCTS_TOTAL = Gauge(
        "catalog_products_total",
        "Total number of active products indexed in the vector database / catalog",
    )

    CATALOG_REVIEWS_TOTAL = Gauge(
        "catalog_reviews_total",
        "Total number of customer reviews indexed in the vector store",
    )
else:
    PIPELINE_LATENCY_SECONDS = _NoOpMetric()
    AGENT_LATENCY_SECONDS = _NoOpMetric()
    PIPELINE_REQUESTS_TOTAL = _NoOpMetric()
    AGENT_CALLS_TOTAL = _NoOpMetric()
    AGENT_ERRORS_TOTAL = _NoOpMetric()
    LLM_TOKENS_TOTAL = _NoOpMetric()
    CATALOG_PRODUCTS_TOTAL = _NoOpMetric()
    CATALOG_REVIEWS_TOTAL = _NoOpMetric()
