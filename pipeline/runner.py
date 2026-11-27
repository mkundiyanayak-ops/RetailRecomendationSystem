"""Pipeline runner with trace ID injection, error resilience, and Prometheus latency tracking."""
import time
import uuid
from typing import Optional
from config import settings
from llm.base import BaseLLMClient
from llm.client import get_llm_client
from models.recommendation_core import RecommendationEngine
from observability.logger import current_agent_name, current_trace_id, get_logger
from observability.metrics import PIPELINE_LATENCY_SECONDS, PIPELINE_REQUESTS_TOTAL
from pipeline.graph import build_recommendation_graph
from rag.retriever import HybridRetriever
from rag.vector_store import ChromaVectorStore
from schemas.recommendation import RecommendationOutput
from schemas.state import AgenticState

logger = get_logger("pipeline_runner")


class RetailRecommendationPipeline:
    """End-to-end multi-agent recommendation pipeline runner."""

    def __init__(
        self,
        llm_client: Optional[BaseLLMClient] = None,
        vector_store: Optional[ChromaVectorStore] = None,
        retriever: Optional[HybridRetriever] = None,
        recommendation_engine: Optional[RecommendationEngine] = None,
        use_amazon_core: bool = True,
    ):
        self.llm = llm_client or get_llm_client()
        self.vector_store = vector_store or (getattr(retriever, "vector_store", None) or ChromaVectorStore())
        self.retriever = retriever or HybridRetriever(vector_store=self.vector_store)
        self.recommendation_engine = recommendation_engine
        self.use_amazon_core = use_amazon_core
        self.app = build_recommendation_graph(
            llm_client=self.llm,
            retriever=self.retriever,
            recommendation_engine=self.recommendation_engine,
            use_amazon_core=self.use_amazon_core,
        )

    def run(
        self,
        query: Optional[str] = "",
        image_path: Optional[str] = None,
        image_base64: Optional[str] = None,
        trace_id: Optional[str] = None,
    ) -> RecommendationOutput:
        """Executes the full 5-agent pipeline for a shopping request."""
        clean_q = (query or "").strip()
        if not clean_q and not image_path and not image_base64:
            raise ValueError("At least one input (text query or image) is required.")

        req_trace_id = trace_id or str(uuid.uuid4())
        current_trace_id.set(req_trace_id)
        current_agent_name.set("pipeline_runner")

        start_time = time.time()
        logger.info(f"Starting recommendation pipeline run (trace_id={req_trace_id}) for query: '{clean_q}' (has_image={bool(image_path or image_base64)})")

        initial_state: AgenticState = {
            "query": clean_q,
            "image_path": image_path,
            "image_base64": image_base64,
            "trace_id": req_trace_id,
            "start_time": start_time,
            "errors": [],
            "agent_latencies": {},
        }

        try:
            final_state = self.app.invoke(initial_state)
            recommendation = final_state.get("recommendation")

            if not recommendation:
                raise RuntimeError("Pipeline failed to generate a recommendation output.")

            duration = time.time() - start_time
            PIPELINE_LATENCY_SECONDS.observe(duration)
            PIPELINE_REQUESTS_TOTAL.labels(status="success").inc()

            logger.info(
                f"Pipeline execution completed successfully in {duration:.3f}s. "
                f"Top pick: {recommendation.top_recommendation.name} (₹{recommendation.price_inr:,.2f})"
            )
            return recommendation

        except Exception as e:
            duration = time.time() - start_time
            PIPELINE_LATENCY_SECONDS.observe(duration)
            PIPELINE_REQUESTS_TOTAL.labels(status="error").inc()
            logger.error(f"Pipeline execution encountered an error: {e}", exc_info=True)
            raise

    def run_stream(
        self,
        query: Optional[str] = "",
        image_path: Optional[str] = None,
        image_base64: Optional[str] = None,
        trace_id: Optional[str] = None,
    ):
        """Streams sequential agent execution events and yields final recommendation."""
        clean_q = (query or "").strip()
        if not clean_q and not image_path and not image_base64:
            raise ValueError("At least one input (text query or image) is required.")

        req_trace_id = trace_id or str(uuid.uuid4())
        current_trace_id.set(req_trace_id)
        current_agent_name.set("pipeline_runner")

        start_time = time.time()
        initial_state: AgenticState = {
            "query": clean_q,
            "image_path": image_path,
            "image_base64": image_base64,
            "trace_id": req_trace_id,
            "start_time": start_time,
            "errors": [],
            "agent_latencies": {},
        }

        accumulated_state = dict(initial_state)
        final_rec: Optional[RecommendationOutput] = None
        route_type = "fast_path"

        # Emit initial router event
        yield {
            "event": "agent_start",
            "agent_id": "router",
            "step": 0,
            "agent_name": "Query Routing Agent",
            "task": "Evaluating query complexity and selecting optimal execution path...",
            "status": "Working",
        }

        try:
            for output in self.app.stream(initial_state):
                for node_name, node_state in output.items():
                    if isinstance(node_state, dict):
                        accumulated_state.update(node_state)
                        if "recommendation" in node_state and node_state["recommendation"]:
                            final_rec = node_state["recommendation"]
                        if "route_type" in node_state:
                            route_type = node_state["route_type"]

                    meta = AGENT_METADATA.get(node_name)
                    if meta:
                        latencies = accumulated_state.get("agent_latencies", {})
                        lat = latencies.get(node_name) or latencies.get(node_name.replace("fast_", "")) or 20.0
                        yield {
                            "event": "agent_step",
                            "agent_id": node_name,
                            "step": meta["step"],
                            "agent_name": meta["name"],
                            "task": meta["task"],
                            "status": "Completed",
                            "latency_ms": lat,
                            "route_type": route_type,
                        }

            if not final_rec:
                final_rec = accumulated_state.get("recommendation")

            if final_rec:
                yield {
                    "event": "complete",
                    "status": "Completed",
                    "message": "Your product recommendations are ready!",
                    "recommendation": final_rec,
                    "route_type": route_type,
                    "intent": accumulated_state.get("intent"),
                }
            else:
                yield {
                    "event": "error",
                    "status": "Failed",
                    "message": "Could not generate product recommendations for this query.",
                }
        except Exception as e:
            logger.error(f"Error in run_stream: {e}", exc_info=True)
            yield {
                "event": "error",
                "status": "Failed",
                "message": f"Pipeline execution failed: {str(e)}",
            }


AGENT_METADATA = {
    "intent_agent": {
        "step": 1,
        "name": "Intent Understanding Agent",
        "task": "Analyzing shopping requirements, budget constraints, and specifications.",
    },
    "retrieval_agent": {
        "step": 2,
        "name": "Product Retrieval Agent",
        "task": "Searching verified fashion catalog for products matching your criteria.",
    },
    "fast_retrieval_agent": {
        "step": 1,
        "name": "Product Retrieval Agent",
        "task": "Finding products that match your requirements.",
    },
    "review_agent": {
        "step": 3,
        "name": "Customer Review Analysis Agent",
        "task": "Evaluating customer feedback, durability insights, and verified ratings.",
    },
    "comparison_agent": {
        "step": 4,
        "name": "Product Comparison Agent",
        "task": "Evaluating trade-offs, pricing differences, and top alternatives.",
    },
    "explanation_agent": {
        "step": 5,
        "name": "Recommendation & Explanation Agent",
        "task": "Preparing grounded explanations and verifying product attributes.",
    },
}

