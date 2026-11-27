"""Agent 2: Grounded Product Retrieval Agent."""
import time
from typing import Any, Dict, List, Optional
from config import settings
from models.recommendation_core import RecommendationEngine, get_recommendation_engine
from observability.logger import current_agent_name, get_logger
from observability.metrics import AGENT_CALLS_TOTAL, AGENT_ERRORS_TOTAL, AGENT_LATENCY_SECONDS
from rag.retriever import HybridRetriever
from schemas.intent import UserIntent
from schemas.product import ProductCandidate, ProductSpec
from schemas.state import AgenticState

logger = get_logger("retrieval_agent")


class RetrievalAgent:
    """Agent 2: Retrieves grounded product candidates from the Amazon Fashion catalog."""

    def __init__(
        self,
        recommendation_engine: Optional[RecommendationEngine] = None,
        retriever: Optional[HybridRetriever] = None,
        use_amazon_core: bool = True,
    ):
        self.recommendation_engine = recommendation_engine
        self.retriever = retriever or HybridRetriever()
        self.use_amazon_core = use_amazon_core

    def run(self, state: AgenticState) -> Dict[str, Any]:
        """Executes Agent 2 node in the LangGraph workflow."""
        agent_name = "retrieval_agent"
        current_agent_name.set(agent_name)
        start_time = time.time()
        AGENT_CALLS_TOTAL.labels(agent=agent_name).inc()

        intent: Optional[UserIntent] = state.get("intent")
        if not intent:
            intent = UserIntent(raw_query=state.get("query", "clothing"))

        logger.info(
            f"Retrieving candidate products for intent: '{intent.purpose}', "
            f"Category: '{intent.category}', Budget: {intent.budget_inr}"
        )

        try:
            candidates: List[ProductCandidate] = []

            # 1. Primary: Use Recommendation Core (TF-IDF + Multi-factor ranking)
            no_results_info = None
            if self.use_amazon_core:
                try:
                    engine = self.recommendation_engine or get_recommendation_engine()
                    brand_val = intent.brand_preference[0] if intent.brand_preference else None
                    dept_val = getattr(intent, "department", None)
                    query_to_search = getattr(intent, "search_query", None) or intent.raw_query
                    color_val = intent.spec_requirements.color if (intent and intent.spec_requirements) else None

                    raw_recs = engine.recommend(
                        category=intent.category,
                        department=dept_val,
                        budget=intent.budget_inr,
                        brand=brand_val,
                        purpose=intent.purpose,
                        query_text=query_to_search,
                        top_k=settings.top_k_candidates,
                        color=color_val,
                    )
                    no_results_info = getattr(engine, "last_no_results_info", None)

                    for rec in raw_recs:
                        factors = rec.get("factors", {})
                        matched: List[str] = []
                        unmatched: List[str] = []

                        if factors.get("budget_match"):
                            matched.append(f"Budget <= ₹{intent.budget_inr:.2f}" if intent.budget_inr else "Within Budget")
                        elif intent.budget_inr:
                            unmatched.append(f"Price ₹{rec['price']:.2f} > Budget ₹{intent.budget_inr:.2f}")

                        if factors.get("category_match"):
                            matched.append(f"Category: {rec['category_name']}")
                        if factors.get("department_match") and rec.get("department"):
                            matched.append(f"Department: {rec['department']}")
                        if factors.get("item_type_match") and rec.get("item_type"):
                            matched.append(f"Item: {rec['item_type']}")
                        if factors.get("color_match") and color_val:
                            matched.append(f"Color: {color_val}")
                        if factors.get("brand_match") and brand_val:
                            matched.append(f"Brand: {rec['brand']}")

                        if getattr(intent, "image_features", None):
                            img_f = intent.image_features
                            color_choice = intent.spec_requirements.color if intent.spec_requirements and intent.spec_requirements.color else img_f.get("dominant_color")
                            if color_choice:
                                matched.append(f"Visual Color: {color_choice}")
                            if img_f.get("style"):
                                matched.append(f"Visual Style: {img_f.get('style')}")

                        prod_specs = rec.get("specs_metadata") if isinstance(rec.get("specs_metadata"), dict) else {}
                        prod_specs["department"] = rec.get("department", "Unisex")
                        if rec.get("item_type"):
                            prod_specs["item_type"] = rec["item_type"]

                        spec_obj = ProductSpec(
                            product_id=rec["product_id"],
                            name=rec["product_name"],
                            brand=rec["brand"],
                            category=rec["category_name"],
                            price_inr=float(rec["price"]),
                            list_price_inr=float(rec.get("list_price") or rec["price"]),
                            rating=float(rec.get("rating") or 0.0),
                            reviews_count=int(rec.get("reviews_count") or 0),
                            description=str(rec.get("description") or ""),
                            specs=prod_specs,
                            is_best_seller=bool(rec.get("is_best_seller", False)),
                            bought_last_month=int(rec.get("bought_in_last_month") or 0),
                            image_url=str(rec.get("image_url") or ""),
                            product_url=str(rec.get("product_url") or ""),
                        )

                        candidates.append(
                            ProductCandidate(
                                product=spec_obj,
                                retrieval_score=float(rec.get("relevance_score") or 0.8),
                                spec_match_score=float(rec.get("final_score") or 0.85),
                                matched_criteria=matched,
                                unmatched_criteria=unmatched,
                            )
                        )
                except Exception as e:
                    logger.warning(f"Recommendation core retrieval encountered error: {e}")

            # 2. Chroma Hybrid Retriever: Only query if use_amazon_core is False (test mode)
            # or if candidates exist and we want to augment with matching items
            if not self.use_amazon_core and len(candidates) < settings.top_k_candidates:
                rag_candidates = self.retriever.retrieve_candidates(
                    intent=intent,
                    top_k=settings.top_k_candidates - len(candidates),
                )
                for rc in rag_candidates:
                    if not any(c.product.product_id == rc.product.product_id for c in candidates):
                        candidates.append(rc)

            duration = time.time() - start_time
            AGENT_LATENCY_SECONDS.labels(agent=agent_name).observe(duration)
            logger.info(f"Retrieved {len(candidates)} product candidates in {duration:.3f}s. Top pick: {candidates[0].product.name if candidates else 'None'}")

            latencies = state.get("agent_latencies", {})
            latencies[agent_name] = round(duration * 1000, 2)

            detected_dept_notice = raw_recs[0].get("dept_adapted_notice") if (self.use_amazon_core and 'raw_recs' in locals() and raw_recs) else None
            if not detected_dept_notice and self.use_amazon_core and 'engine' in locals():
                detected_dept_notice = getattr(engine, "last_dept_adapted_notice", None)

            return_data = {
                "candidates": candidates,
                "agent_latencies": latencies,
            }
            if not candidates and not no_results_info:
                no_results_info = {
                    "reason": "product_not_found",
                    "message": f"No matching products found in the catalog for your query. Try broadening your terms or relaxing filters.",
                    "suggestions": ["Tops & Shirts", "Dresses & Jumpsuits", "Shoes & Footwear", "Pants & Leggings", "Socks & Hosiery", "Jewelry & Watches", "Bags & Luggage"],
                }
            if no_results_info:
                return_data["no_results_info"] = no_results_info
            if detected_dept_notice:
                return_data["dept_adapted_notice"] = detected_dept_notice
            return return_data

        except Exception as e:
            AGENT_ERRORS_TOTAL.labels(agent=agent_name).inc()
            logger.error(f"Retrieval agent failed: {e}", exc_info=True)
            errors = state.get("errors", [])
            errors.append(f"retrieval_agent_error: {str(e)}")
            return {
                "candidates": [],
                "errors": errors,
                "no_results_info": {
                    "reason": "retrieval_error",
                    "message": f"Unable to retrieve catalog products: {str(e)}",
                    "suggestions": ["Tops & Shirts", "Dresses & Jumpsuits", "Shoes & Footwear"],
                },
            }
