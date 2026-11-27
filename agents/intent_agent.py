"""Agent 1: Intent and Constraint Extraction Agent."""
import re
import time
from typing import Any, Dict, Optional
from agents.image_stub import (
    InvalidImageError,
    VisionConfigurationError,
    parse_image_intent,
)
from llm.base import BaseLLMClient
from llm.client import get_llm_client
from observability.logger import current_agent_name, get_logger
from observability.metrics import AGENT_CALLS_TOTAL, AGENT_ERRORS_TOTAL, AGENT_LATENCY_SECONDS
from schemas.intent import (
    SpecRequirements,
    UserIntent,
    detect_non_fashion_query,
    extract_budget_and_currency,
    extract_budget_from_query,
    extract_color_from_query,
    extract_department_from_query,
    extract_item_type_from_query,
)
from schemas.state import AgenticState

logger = get_logger("intent_agent")

INTENT_EXTRACTION_SYSTEM_PROMPT = """You are an expert fashion retail AI intent parser.
Given a user query and optional image attributes, extract structured intent.
Extract:
- category: Standardized fashion category (e.g. Tops & Shirts, Pants & Leggings, Dresses & Jumpsuits, Socks & Hosiery, Shoes & Footwear, Outerwear & Jackets, Jewelry & Watches, Bags & Luggage, Swimwear, Underwear & Sleepwear).
- department: Men, Women, Unisex, Kids.
- purpose: Primary occasion / use (e.g. Athletic & Gym, Casual Daily Wear, Party & Formal, Lounge & Comfort, Work & Office).
- budget_inr: Numeric budget ceiling if mentioned, or null.
- brand_preference: List of brand names requested.
- spec_requirements: Dictionary with material, color, fit_style, closure, pattern.
- confidence_score: Float between 0.0 and 1.0.

Output MUST be valid JSON only."""


def extract_color_from_query(query: str) -> Optional[str]:
    """Extracts explicit color mentions from natural language query."""
    q = query.lower()
    colors = [
        "black", "white", "blue", "red", "green", "yellow", "pink", "grey", "gray",
        "brown", "beige", "navy", "purple", "orange", "gold", "silver", "maroon", "teal"
    ]
    for c in colors:
        if re.search(r"\b" + re.escape(c) + r"\b", q):
            return c.capitalize()
    return None


class IntentAgent:
    """Agent 1: Extracts structured fashion requirements and constraints."""

    def __init__(self, llm_client: Optional[BaseLLMClient] = None):
        self.llm = llm_client or get_llm_client()

    def run(self, state: AgenticState) -> Dict[str, Any]:
        """Executes Agent 1 node in the LangGraph workflow."""
        agent_name = "intent_agent"
        current_agent_name.set(agent_name)
        start_time = time.time()
        AGENT_CALLS_TOTAL.labels(agent=agent_name).inc()

        query = (state.get("query") or "").strip()
        query = re.sub(r"\bkurtha(s?)\b", r"kurta\1", query, flags=re.IGNORECASE)
        image_path = state.get("image_path")
        image_base64 = state.get("image_base64")
        has_image = bool(image_path or image_base64)

        logger.info(f"Parsing intent for query: '{query}' (has_image={has_image})")

        try:
            # 1. Process visual image context if provided
            image_features = {}
            if has_image:
                image_features = parse_image_intent(
                    image_path=image_path,
                    image_base64=image_base64,
                    llm_client=self.llm,
                    raise_on_config_error=True,
                )

            # 2. Rule-based fast baseline extraction from user query
            extracted_budget, detected_curr, norm_inr = extract_budget_and_currency(query) if query else (None, None, None)
            extracted_dept = extract_department_from_query(query) if query else None
            extracted_item_type = extract_item_type_from_query(query) if query else None
            extracted_color = extract_color_from_query(query) if query else None
            non_fashion_kw = detect_non_fashion_query(query) if query else None

            # 3. LLM structured extraction if query is present
            raw_json: Dict[str, Any] = {}
            if query:
                prompt = f"User Query: {query}"
                if image_features:
                    prompt += f"\nImage Visual Features: {image_features}"

                raw_json = self.llm.generate_json(
                    prompt=prompt,
                    system_instruction=INTENT_EXTRACTION_SYSTEM_PROMPT,
                )

            # Merge heuristics with LLM output
            if extracted_budget is not None and not raw_json.get("budget_inr"):
                raw_json["budget_inr"] = extracted_budget

            # Resolve Category: query/LLM takes precedence, else image category
            category = (
                raw_json.get("category")
                or (image_features.get("category") if image_features else None)
                or "Apparel & Fashion"
            )

            # Resolve Department: user query takes precedence, else LLM, else image department
            department = (
                extracted_dept
                or raw_json.get("department")
                or (image_features.get("department") if image_features else None)
                or "Unisex"
            )

            # Resolve Item Type: user query takes precedence, else LLM, else image item_type
            item_type = (
                extracted_item_type
                or raw_json.get("item_type")
                or (image_features.get("item_type") if image_features else None)
            )

            # Resolve Purpose:
            purpose = (
                raw_json.get("purpose")
                or (image_features.get("occasion") if image_features else None)
                or "Casual Daily Wear"
            )

            # Resolve Budget:
            budget_val = extracted_budget if extracted_budget is not None else raw_json.get("budget_inr")

            # Resolve Color: explicit user text color overrides image dominant color!
            color_val = (
                extracted_color
                or (raw_json.get("spec_requirements", {}).get("color") if raw_json else None)
                or (image_features.get("dominant_color") if image_features else None)
            )

            # Resolve Pattern:
            pattern_val = (
                (raw_json.get("spec_requirements", {}).get("pattern") if raw_json else None)
                or (image_features.get("pattern") if image_features else None)
            )

            # Resolve Fit / Style:
            fit_style_val = (
                (raw_json.get("spec_requirements", {}).get("fit_style") if raw_json else None)
                or (image_features.get("style") if image_features else None)
            )

            specs_dict = raw_json.get("spec_requirements") or {}
            spec_reqs = SpecRequirements(
                department=department,
                material=specs_dict.get("material"),
                occasion=specs_dict.get("occasion") or purpose,
                fit_style=fit_style_val,
                color=color_val,
                closure=specs_dict.get("closure"),
                pattern=pattern_val,
            )

            # Formulate refined combined search query for catalog retrieval
            if query and image_features:
                visual_terms = []
                if item_type and item_type.lower() not in query.lower():
                    visual_terms.append(item_type)
                if image_features.get("style") and image_features.get("style").lower() not in query.lower():
                    visual_terms.append(image_features.get("style"))
                if not extracted_color and image_features.get("dominant_color"):
                    visual_terms.append(image_features.get("dominant_color"))
                combined_search = f"{query} {' '.join(visual_terms)}".strip()
            elif image_features:
                combined_search = (
                    image_features.get("visual_search_query")
                    or f"{color_val or ''} {pattern_val or ''} {item_type or category}".strip()
                )
            else:
                combined_search = query

            if item_type == "kurta" and "kurti" not in combined_search.lower():
                combined_search = f"{combined_search} kurti tunic".strip()

            effective_raw_query = query if query else combined_search

            intent = UserIntent(
                raw_query=effective_raw_query,
                search_query=combined_search,
                category=category,
                department=department,
                item_type=item_type,
                purpose=purpose,
                budget_inr=float(budget_val) if budget_val is not None else None,
                budget_raw=float(extracted_budget) if extracted_budget is not None else (float(budget_val) if budget_val is not None else None),
                budget_currency=detected_curr,
                budget_normalized_inr=float(norm_inr) if norm_inr is not None else (float(budget_val) if budget_val is not None else None),
                brand_preference=raw_json.get("brand_preference") or [],
                spec_requirements=spec_reqs,
                confidence_score=float(raw_json.get("confidence_score", 0.95)),
                image_features=image_features if image_features else None,
                non_fashion_keyword=non_fashion_kw,
            )

            duration = time.time() - start_time
            AGENT_LATENCY_SECONDS.labels(agent=agent_name).observe(duration)
            logger.info(
                f"Intent extracted successfully in {duration:.3f}s: "
                f"Category={intent.category}, ItemType={intent.item_type}, Budget={intent.budget_inr}, "
                f"Color={spec_reqs.color}, Purpose={intent.purpose}, Department={intent.department}"
            )

            latencies = state.get("agent_latencies", {})
            latencies[agent_name] = round(duration * 1000, 2)

            return {
                "intent": intent,
                "agent_latencies": latencies,
            }

        except (InvalidImageError, VisionConfigurationError) as ve:
            AGENT_ERRORS_TOTAL.labels(agent=agent_name).inc()
            logger.error(f"Image processing error in intent agent: {ve}")
            raise
        except Exception as e:
            AGENT_ERRORS_TOTAL.labels(agent=agent_name).inc()
            logger.error(f"Intent extraction failed: {e}", exc_info=True)
            fallback_intent = UserIntent(
                raw_query=query or "fashion apparel",
                category="Apparel & Fashion",
                purpose="Casual Daily Wear",
                budget_inr=extract_budget_from_query(query) if query else None,
                confidence_score=0.5,
            )
            errors = state.get("errors", [])
            errors.append(f"intent_agent_error: {str(e)}")
            return {
                "intent": fallback_intent,
                "errors": errors,
            }
