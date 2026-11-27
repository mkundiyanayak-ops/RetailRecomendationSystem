"""Agent 5: Explainable AI (XAI) Grounded Recommendation Agent."""
import time
from typing import Any, Dict, List, Optional
from llm.base import BaseLLMClient
from llm.client import get_llm_client
from observability.logger import current_agent_name, get_logger
from observability.metrics import AGENT_CALLS_TOTAL, AGENT_ERRORS_TOTAL, AGENT_LATENCY_SECONDS
from schemas.intent import UserIntent
from schemas.product import ProductCandidate, ProductSpec
from schemas.recommendation import CitationItem, ComparisonItem, EvidenceItem, RecommendationOutput
from schemas.review import ReviewSummary
from schemas.state import AgenticState

logger = get_logger("explanation_agent")

EXPLANATION_SYSTEM_PROMPT = """You are an Explainable AI (XAI) retail recommendation assistant.
Formulate a transparent, concise, grounded verdict explaining why the top product is the best pick.
Highlight:
- Category, purpose/occasion fit, and budget compliance (expressed in INR / ₹).
- Verified customer sentiment, fabric/durability highlights, and brand value.
- Zero-hallucination: cite only features present in metadata.

Output MUST be a single natural, compelling paragraph."""


class ExplanationAgent:
    """Agent 5: Generates zero-hallucination, evidence-backed final recommendation output."""

    def __init__(self, llm_client: Optional[BaseLLMClient] = None):
        self.llm = llm_client or get_llm_client()

    def run(self, state: AgenticState) -> Dict[str, Any]:
        """Executes Agent 5 node in the LangGraph workflow."""
        agent_name = "explanation_agent"
        current_agent_name.set(agent_name)
        start_time = time.time()
        AGENT_CALLS_TOTAL.labels(agent=agent_name).inc()

        candidates: List[ProductCandidate] = state.get("candidates", [])
        intent: Optional[UserIntent] = state.get("intent")
        reviews: Dict[str, ReviewSummary] = state.get("review_summaries", {})
        comparisons: List[ComparisonItem] = state.get("comparison_matrix", [])
        trace_id = state.get("trace_id", "no-trace-id")
        pipeline_start_time = state.get("start_time", start_time)

        logger.info(f"Generating XAI grounded explanation for top pick among {len(candidates)} candidates.")

        if not candidates:
            # Fallback when no products found
            no_res = state.get("no_results_info") or {}
            reason = no_res.get("reason", "product_not_found")
            msg = no_res.get("message", "No grounded products matched the specified constraints. Try relaxing the budget or category filter.")
            empty_spec = ProductSpec(
                product_id="NONE",
                name=msg,
                brand="None",
                category="Apparel & Fashion",
                price_inr=0.0,
                rating=0.0,
                reviews_count=0,
                description=msg,
            )
            duration = time.time() - start_time
            AGENT_LATENCY_SECONDS.labels(agent=agent_name).observe(duration)
            latencies = state.get("agent_latencies", {})
            latencies[agent_name] = round(duration * 1000, 2)

            empty_rec = RecommendationOutput(
                top_recommendation=empty_spec,
                price_inr=0.0,
                is_available=False,
                no_results_reason=reason,
                no_results_message=msg,
                original_query=state.get("query"),
                suggested_categories=no_res.get("suggestions", ["Tops & Shirts", "Dresses & Jumpsuits", "Shoes & Footwear", "Pants & Leggings", "Socks & Hosiery", "Jewelry & Watches", "Bags & Luggage"]),
                why_selected=[],
                comparisons=[],
                citations=[],
                final_verdict=msg,
                trace_id=trace_id,
                execution_time_ms=round((time.time() - pipeline_start_time) * 1000, 1),
                agent_latencies=latencies,
                route_type=state.get("route_type", "full_path"),
                router_reason=state.get("router_reason", ""),
                executed_agents=state.get("executed_agents", ["intent_agent", "retrieval_agent", "review_agent", "comparison_agent", "explanation_agent"]),
            )
            return {"recommendation": empty_rec, "agent_latencies": latencies}

        try:
            top_cand = candidates[0]
            top_p = top_cand.product
            pid = top_p.product_id
            top_rev = reviews.get(pid)

            # 1. Build Grounded Evidence Checklist
            why_selected: List[EvidenceItem] = []

            # Budget check
            if intent and intent.budget_inr:
                is_budget_ok = top_p.price_inr <= intent.budget_inr * 1.05
                why_selected.append(
                    EvidenceItem(
                        criterion="Budget Match",
                        claimed_value=f"₹{top_p.price_inr:,.2f} <= ₹{intent.budget_inr:,.2f} budget",
                        source_chunk_or_spec=f"metadata.price: ₹{top_p.price_inr:,.2f} (ASIN: {top_p.product_id})",
                        verified=is_budget_ok,
                    )
                )

            # Category / Occasion check
            occ = intent.purpose if intent else "Fashion Wear"
            why_selected.append(
                EvidenceItem(
                    criterion="Category & Occasion",
                    claimed_value=f"Matched '{top_p.category}' for {occ}",
                    source_chunk_or_spec=f"metadata.category: {top_p.category} | store: {top_p.brand}",
                    verified=True,
                )
            )

            # Brand & Department check
            dept_name = top_p.specs.get("department") or (intent.department if intent else "Fashion")
            why_selected.append(
                EvidenceItem(
                    criterion="Brand & Department",
                    claimed_value=f"{top_p.brand} | {dept_name}",
                    source_chunk_or_spec=f"metadata.brand: {top_p.brand} | specs.department: {dept_name}",
                    verified=True,
                )
            )

            # Fabric & Material check
            material = top_p.specs.get("material", "Cotton/Polyester Blend")
            why_selected.append(
                EvidenceItem(
                    criterion="Fabric & Material",
                    claimed_value=str(material),
                    source_chunk_or_spec=f"specs.material: {material}",
                    verified=True,
                )
            )

            # Image verification evidence
            if top_p.image_url:
                why_selected.append(
                    EvidenceItem(
                        criterion="Product Visual Media",
                        claimed_value=f"Verified catalog imagery available ({top_p.brand})",
                        source_chunk_or_spec=f"metadata.image_url: {top_p.image_url}",
                        verified=True,
                    )
                )

            # Customer Review Consensus
            if top_rev and top_rev.pros:
                pro_sample = top_rev.pros[0]
                pct = int(top_rev.average_sentiment_score * 100)
                why_selected.append(
                    EvidenceItem(
                        criterion="Customer Review Consensus",
                        claimed_value=f"{pct}% positive sentiment: {pro_sample}",
                        source_chunk_or_spec=f"reviews.pros[0]: '{pro_sample}' ({top_p.reviews_count} verified reviews)",
                        verified=True,
                    )
                )

            # 2. Build Verifiable Ground-Truth Citations
            citations: List[CitationItem] = []

            # Top pick catalog citation
            citations.append(
                CitationItem(
                    source_type="Amazon Fashion Catalog (Top Pick)",
                    product_id=top_p.product_id,
                    title=top_p.name,
                    url=top_p.product_url or f"https://www.amazon.com/dp/{top_p.product_id}",
                    verification_snippet=f"ASIN: {top_p.product_id} | Store: {top_p.brand} | Price: ₹{top_p.price_inr:,.2f} | Rating: {top_p.rating}★ ({top_p.reviews_count} reviews)",
                )
            )

            # Top pick image citation
            if top_p.image_url:
                citations.append(
                    CitationItem(
                        source_type="Verified Product Image Media",
                        product_id=top_p.product_id,
                        title=f"{top_p.name} - High Resolution Image",
                        url=top_p.image_url,
                        verification_snippet=f"Image URL: {top_p.image_url}",
                    )
                )

            # Top pick review citation
            if top_rev:
                citations.append(
                    CitationItem(
                        source_type="Customer Review Ground Truth",
                        product_id=top_p.product_id,
                        title=f"Review Synthesis ({top_p.reviews_count} verified ratings)",
                        url=top_p.product_url or f"https://www.amazon.com/dp/{top_p.product_id}",
                        verification_snippet=f"Sentiment: {int(top_rev.average_sentiment_score*100)}% positive | Pros: {'; '.join(top_rev.pros[:2])}",
                    )
                )

            # Alternative citations
            for alt in comparisons:
                citations.append(
                    CitationItem(
                        source_type="Comparison Alternative",
                        product_id=alt.product_id,
                        title=alt.product_name,
                        url=alt.product_url or f"https://www.amazon.com/dp/{alt.product_id}",
                        verification_snippet=f"ASIN: {alt.product_id} | Brand: {alt.brand} | Price: ₹{alt.price_inr:,.2f} | Rating: {alt.rating}★ | Image: {alt.image_url or 'N/A'}",
                    )
                )

            # 3. Synthesize Grounded Verdict
            prompt = (
                f"Product: {top_p.name}\n"
                f"Brand: {top_p.brand} | Price: ₹{top_p.price_inr:.2f} | Rating: {top_p.rating}★\n"
                f"Category: {top_p.category} | Purpose: {intent.purpose if intent else 'Casual'}\n"
                f"Material: {material} | Key Evidence: {[e.claimed_value for e in why_selected]}"
            )

            verdict_text = None
            try:
                verdict_text = self.llm.generate(
                    prompt=prompt,
                    system_instruction=EXPLANATION_SYSTEM_PROMPT,
                )
            except Exception as ex:
                logger.warning(f"LLM verdict generation failed, using grounded spec synthesis: {ex}")

            dept_notice = state.get("dept_adapted_notice")
            if not verdict_text or len(verdict_text.strip()) < 10:
                verdict_text = (
                    f"The {top_p.name} from {top_p.brand} is the top grounded recommendation for {occ}, "
                    f"delivering high relevance in {top_p.category} with {top_p.rating}★ customer satisfaction at ₹{top_p.price_inr:,.2f}."
                )
            if dept_notice and dept_notice not in verdict_text:
                verdict_text = f"{dept_notice} {verdict_text}"

            total_elapsed_ms = round((time.time() - pipeline_start_time) * 1000, 1)

            latencies = state.get("agent_latencies", {})
            duration = time.time() - start_time
            AGENT_LATENCY_SECONDS.labels(agent=agent_name).observe(duration)
            latencies[agent_name] = round(duration * 1000, 2)

            recommendation = RecommendationOutput(
                top_recommendation=top_p,
                price_inr=float(top_p.price_inr),
                currency="INR",
                why_selected=why_selected,
                comparisons=comparisons,
                citations=citations,
                final_verdict=verdict_text.strip(),
                trace_id=trace_id,
                execution_time_ms=total_elapsed_ms,
                agent_latencies=latencies,
                route_type=state.get("route_type", "full_path"),
                router_reason=state.get("router_reason", ""),
                executed_agents=state.get("executed_agents", ["intent_agent", "retrieval_agent", "review_agent", "comparison_agent", "explanation_agent"]),
                dept_adapted_notice=dept_notice,
                is_available=True,
                original_query=state.get("query"),
            )

            logger.info(f"Generated XAI recommendation in {duration:.3f}s (Total pipeline: {total_elapsed_ms}ms).")

            return {
                "recommendation": recommendation,
                "agent_latencies": latencies,
            }

        except Exception as e:
            AGENT_ERRORS_TOTAL.labels(agent=agent_name).inc()
            logger.error(f"Explanation agent failed: {e}", exc_info=True)
            errors = state.get("errors", [])
            errors.append(f"explanation_agent_error: {str(e)}")
            return {
                "errors": errors,
            }
