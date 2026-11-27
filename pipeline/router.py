"""Cascading Router: Lightweight query complexity classification for multi-agent dispatch."""
import re
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field
from observability.logger import get_logger

logger = get_logger("cascading_router")


class RouteDecision(BaseModel):
    """Structured decision returned by the cascading router."""
    route: str = Field(..., description="'fast_path' (1 agent) or 'full_path' (5 agents)")
    confidence: float = Field(default=0.95, description="Classification confidence score")
    signals_detected: List[str] = Field(default_factory=list, description="Extracted complexity or simplicity signals")
    reason: str = Field(..., description="Human-readable explanation of router dispatch decision")
    complexity_score: float = Field(default=0.0, description="Normalized query complexity score [0.0 - 1.0]")
    executed_agents: List[str] = Field(default_factory=list, description="Agents designated for execution")


# Specific complexity signals: comparative words, technical terms, specific constraints
COMPLEX_KEYWORDS = [
    "marathon", "under", "below", "less than", "greater than", "above", "between",
    "best", "top", "compare", "vs", "versus", "recommend for", "recommend me",
    "top rated", "which is better", "difference between", "budget", "cheapest",
    "premium", "wedding", "office", "formal", "party", "athletic", "gym", "workout",
    "trail", "breathable", "cotton", "leather", "waterproof", "cushioned", "durable",
    "moisture", "compression", "sizing", "arch support", "oversized", "slim fit"
]

# Simple browsing/lookup signals
SIMPLE_KEYWORDS = [
    "show", "find", "list", "browse", "get", "see", "display", "search", "look for"
]

# Regex patterns detecting explicit budget or numeric constraints (e.g. "under ₹5k", "under 500", "5k", "< 1000")
BUDGET_REGEX = re.compile(
    r"\b(?:under|below|less\s+than|within|budget\s*(?:of)?)\s*(?:₹|rs\.?|inr)?\s*(\d+(?:k)?)\b"
    r"|\b(\d+)\s*(?:k\b|inr\b|rs\b|rupees\b)"
    r"|[₹$]\s*(\d+(?:k)?)",
    re.IGNORECASE,
)

COMPARISON_REGEX = re.compile(
    r"\b(?:vs\.?|versus|compare|difference|which\s+(?:is\s+)?better)\b",
    re.IGNORECASE,
)


def classify_query_complexity(
    query: str,
    image_base64: Optional[str] = None,
    image_path: Optional[str] = None,
) -> RouteDecision:
    """Classifies query complexity before executing expensive agent reasoning.
    
    Routes:
    - 'fast_path' (1 Agent): Direct catalog retrieval for simple browsing queries (e.g., 'show me shoes').
    - 'full_path' (5 Agents): Complete multi-agent pipeline for constrained/comparative queries
      (e.g., 'best running shoes for marathon under ₹5k').
    """
    clean_query = (query or "").strip()
    query_lower = clean_query.lower()
    signals: List[str] = []
    complexity_points = 0.0

    # Signal 1: Multimodal image input attached
    if image_base64 or image_path:
        signals.append("multimodal_image_attached")
        complexity_points += 0.6

    # Signal 2: Specific budget / numeric constraints
    budget_matches = BUDGET_REGEX.findall(query_lower)
    if budget_matches:
        flat_matches = [m for group in budget_matches for m in group if m]
        signals.append(f"budget_constraint({', '.join(flat_matches)})")
        complexity_points += 0.45

    # Signal 3: Comparative syntax ("vs", "compare", "which is better")
    if COMPARISON_REGEX.search(query_lower):
        signals.append("comparative_analysis")
        complexity_points += 0.4

    # Signal 4: Specific complex keywords (marathon, best, under, recommend for, etc.)
    matched_complex_kw = [kw for kw in COMPLEX_KEYWORDS if kw in query_lower]
    if matched_complex_kw:
        signals.append(f"complex_vocabulary({', '.join(matched_complex_kw[:4])})")
        complexity_points += 0.25 * len(matched_complex_kw)

    # Signal 5: Context length & word count
    words = clean_query.split()
    word_count = len(words)
    if word_count >= 7:
        signals.append(f"extended_context({word_count}_words)")
        complexity_points += 0.2

    # Signal 6: Simple browsing signals
    matched_simple_kw = [kw for kw in SIMPLE_KEYWORDS if kw in query_lower]
    if matched_simple_kw and not matched_complex_kw and not budget_matches:
        signals.append(f"browsing_intent({', '.join(matched_simple_kw)})")
        complexity_points -= 0.3

    # Normalize complexity score
    normalized_complexity = max(0.0, min(1.0, complexity_points))

    # Route decision threshold
    # A single complex signal like "under 5k", "marathon", or "best" triggers full path
    is_complex = (
        (image_base64 is not None or image_path is not None)
        or bool(budget_matches)
        or bool(matched_complex_kw)
        or (word_count >= 7)
        or (normalized_complexity >= 0.35)
    )

    if is_complex:
        reason = (
            f"Complex multi-attribute constraints detected ({'; '.join(signals) or 'multi-criteria'}) → "
            "Dispatched to full 5-Agent LangGraph Pipeline (Intent → Retrieval → Review → Comparison → XAI Verdict)."
        )
        decision = RouteDecision(
            route="full_path",
            confidence=0.96,
            signals_detected=signals,
            reason=reason,
            complexity_score=round(normalized_complexity, 2),
            executed_agents=[
                "intent_agent",
                "retrieval_agent",
                "review_agent",
                "comparison_agent",
                "explanation_agent",
            ],
        )
    else:
        reason = (
            f"Simple browsing query detected ({'; '.join(signals) or 'direct lookup'}) → "
            "Fast Path dispatched: Executing 1 Agent (Grounded Retrieval Core), bypassing 4 agents to save ~95% latency."
        )
        decision = RouteDecision(
            route="fast_path",
            confidence=0.95,
            signals_detected=signals,
            reason=reason,
            complexity_score=round(normalized_complexity, 2),
            executed_agents=["retrieval_agent"],
        )

    logger.info(
        f"Cascading Router decision for query '{query}': {decision.route.upper()} "
        f"(Complexity: {decision.complexity_score}, Signals: {decision.signals_detected})"
    )
    return decision
