"""Agent 4: Multi-Attribute Product Comparison and Trade-off Analysis Agent."""
import time
from typing import Any, Dict, List, Optional
from observability.logger import current_agent_name, get_logger
from observability.metrics import AGENT_CALLS_TOTAL, AGENT_ERRORS_TOTAL, AGENT_LATENCY_SECONDS
from schemas.product import ProductCandidate
from schemas.recommendation import ComparisonItem
from schemas.review import ReviewSummary
from schemas.state import AgenticState

logger = get_logger("comparison_agent")


class ComparisonAgent:
    """Agent 4: Evaluates candidate trade-offs and builds a comparison matrix."""

    def run(self, state: AgenticState) -> Dict[str, Any]:
        """Executes Agent 4 node in the LangGraph workflow."""
        agent_name = "comparison_agent"
        current_agent_name.set(agent_name)
        start_time = time.time()
        AGENT_CALLS_TOTAL.labels(agent=agent_name).inc()

        candidates: List[ProductCandidate] = state.get("candidates", [])
        reviews: Dict[str, ReviewSummary] = state.get("review_summaries", {})

        logger.info(f"Comparing {len(candidates)} candidate products against rubric.")

        if not candidates:
            duration = time.time() - start_time
            AGENT_LATENCY_SECONDS.labels(agent=agent_name).observe(duration)
            latencies = state.get("agent_latencies", {})
            latencies[agent_name] = round(duration * 1000, 2)
            return {"comparison_matrix": [], "agent_latencies": latencies}

        try:
            top_cand = candidates[0]
            top_p = top_cand.product
            comparisons: List[ComparisonItem] = []

            # Compare alternative candidates against top pick
            for alt in candidates[1:4]:
                alt_p = alt.product
                differentiators: List[str] = []

                # 1. Price comparison
                price_diff = alt_p.price_inr - top_p.price_inr
                if abs(price_diff) >= 1.0:
                    if price_diff > 0:
                        differentiators.append(f"₹{price_diff:.2f} more expensive")
                    else:
                        differentiators.append(f"₹{abs(price_diff):.2f} lower price")

                # 2. Brand comparison
                if alt_p.brand.lower() != top_p.brand.lower():
                    differentiators.append(f"Brand: {alt_p.brand} vs {top_p.brand}")

                # 3. Department / Fit comparison
                alt_dept = alt_p.specs.get("department") or alt_p.category
                top_dept = top_p.specs.get("department") or top_p.category
                if str(alt_dept).lower() != str(top_dept).lower():
                    differentiators.append(f"Department: {alt_dept} (vs {top_dept})")

                # 4. Rating & Reviews comparison
                if alt_p.rating != top_p.rating:
                    differentiators.append(
                        f"{'Higher' if alt_p.rating > top_p.rating else 'Lower'} rated: {alt_p.rating}★ vs {top_p.rating}★"
                    )

                # 5. Review sentiment difference
                alt_summary = reviews.get(alt_p.product_id)
                if alt_summary and alt_summary.pros:
                    differentiators.append(f"Customer feedback: {alt_summary.pros[0]}")

                # Tradeoff summary
                if price_diff < 0:
                    tradeoff = f"Budget-friendly option at ₹{alt_p.price_inr:.2f}, but has {alt_p.rating}★ rating compared to top pick's {top_p.rating}★."
                elif alt_p.rating > top_p.rating:
                    tradeoff = f"Higher customer rating ({alt_p.rating}★) at ₹{alt_p.price_inr:.2f}."
                else:
                    tradeoff = f"Solid alternative with {alt_p.rating}★ rating from {alt_p.brand}."

                comparisons.append(
                    ComparisonItem(
                        product_id=alt_p.product_id,
                        product_name=alt_p.name,
                        brand=alt_p.brand,
                        price_inr=float(alt_p.price_inr),
                        rating=float(alt_p.rating),
                        image_url=alt_p.image_url,
                        product_url=alt_p.product_url or f"https://www.amazon.com/dp/{alt_p.product_id}",
                        key_differentiators=differentiators,
                        relative_tradeoff=tradeoff,
                        category=alt_p.category or "Apparel & Fashion",
                        department=alt_dept or "Unisex",
                        reviews_count=int(getattr(alt_p, "reviews_count", 0) or 0),
                        specs=alt_p.specs or {},
                    )
                )

            duration = time.time() - start_time
            AGENT_LATENCY_SECONDS.labels(agent=agent_name).observe(duration)
            logger.info(f"Built comparison matrix with {len(comparisons)} alternatives in {duration:.3f}s.")

            latencies = state.get("agent_latencies", {})
            latencies[agent_name] = round(duration * 1000, 2)

            return {
                "comparison_matrix": comparisons,
                "agent_latencies": latencies,
            }

        except Exception as e:
            AGENT_ERRORS_TOTAL.labels(agent=agent_name).inc()
            logger.error(f"Comparison agent failed: {e}", exc_info=True)
            errors = state.get("errors", [])
            errors.append(f"comparison_agent_error: {str(e)}")
            return {
                "comparison_matrix": [],
                "errors": errors,
            }
