"""Prometheus metrics server runner."""
import threading
from config import settings
from observability.logger import get_logger

logger = get_logger("metrics_server")
_server_started = False
_server_lock = threading.Lock()


def start_metrics_server(port: int = settings.metrics_port) -> None:
    """Starts Prometheus HTTP metrics server in a background daemon thread if enabled."""
    global _server_started
    if not settings.enable_metrics_server:
        logger.debug("Metrics server disabled in config settings.")
        return

    with _server_lock:
        if _server_started:
            return
        try:
            from prometheus_client import start_http_server
            start_http_server(port)
            _server_started = True
            logger.info(f"Prometheus metrics server started on port {port} (/metrics endpoint active)")
        except ImportError:
            logger.info("prometheus_client package not installed; skipping standalone metrics server.")
        except Exception as e:
            logger.warning(f"Could not start metrics server on port {port}: {e}")
