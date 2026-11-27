"""LangGraph pipeline execution state schema."""
from typing import Any, Dict, List, Optional
from typing_extensions import TypedDict
from schemas.intent import UserIntent
from schemas.product import ProductCandidate
from schemas.recommendation import ComparisonItem, RecommendationOutput
from schemas.review import ReviewSummary


class AgenticState(TypedDict, total=False):
    """Shared state passed between the 5 agents across the LangGraph workflow."""
    query: str
    image_path: Optional[str]
    image_base64: Optional[str]
    trace_id: str
    start_time: float

    # Agent 1 Outputs (Intent Agent)
    intent: Optional[UserIntent]

    # Agent 2 Outputs (Retrieval Agent)
    candidates: List[ProductCandidate]
    no_results_info: Optional[Dict[str, Any]]

    # Agent 3 Outputs (Review Agent)
    review_summaries: Dict[str, ReviewSummary]

    # Agent 4 Outputs (Comparison Agent)
    comparison_matrix: List[ComparisonItem]

    # Agent 5 Outputs (Explanation Agent)
    recommendation: Optional[RecommendationOutput]

    # Cascading Router Metadata
    route_type: Optional[str]
    router_reason: Optional[str]
    executed_agents: Optional[List[str]]
    dept_adapted_notice: Optional[str]

    # Diagnostics
    errors: List[str]
    agent_latencies: Dict[str, float]
