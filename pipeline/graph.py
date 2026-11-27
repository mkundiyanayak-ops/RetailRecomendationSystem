"""LangGraph StateGraph workflow definition orchestrating the cascading router and agents."""
import time
from typing import Any, Dict, List, Optional
from langgraph.graph import StateGraph, END
from agents.intent_agent import IntentAgent
from agents.retrieval_agent import RetrievalAgent
from agents.review_agent import ReviewAgent
from agents.comparison_agent import ComparisonAgent
from agents.explanation_agent import ExplanationAgent
from llm.base import BaseLLMClient
from models.recommendation_core import RecommendationEngine
from observability.logger import current_agent_name, get_logger
from observability.metrics import AGENT_CALLS_TOTAL, AGENT_LATENCY_SECONDS
from pipeline.router import classify_query_complexity
from rag.retriever import HybridRetriever
from schemas.product import ProductCandidate, ProductSpec
from schemas.recommendation import CitationItem, ComparisonItem, EvidenceItem, RecommendationOutput
from schemas.state import AgenticState

logger = get_logger("graph_pipeline")


def build_recommendation_graph(
    llm_client: Optional[BaseLLMClient] = None,
    retriever: Optional[HybridRetriever] = None,
    recommendation_engine: Optional[RecommendationEngine] = None,
    use_amazon_core: bool = True,
) -> StateGraph:
    """Constructs and compiles the cascading router + LangGraph execution pipeline."""
    # Instantiate agents
    intent_agent = IntentAgent(llm_client=llm_client)
    retrieval_agent = RetrievalAgent(
        recommendation_engine=recommendation_engine,
        retriever=retriever,
        use_amazon_core=use_amazon_core,
    )
    review_agent = ReviewAgent(retriever=retriever, llm_client=llm_client)
    comparison_agent = ComparisonAgent()
    explanation_agent = ExplanationAgent(llm_client=llm_client)

    # 1. Router Classification Node
    def router_node(state: AgenticState) -> Dict[str, Any]:
        """Cascading router node classifying query complexity before agent reasoning."""
        query = state.get("query", "")
        img_b64 = state.get("image_base64")
        img_path = state.get("image_path")
        decision = classify_query_complexity(query=query, image_base64=img_b64, image_path=img_path)
        logger.info(f"LangGraph Router classified route as '{decision.route}' for query: '{query}'")
        return {
            "route_type": decision.route,
            "router_reason": decision.reason,
            "executed_agents": decision.executed_agents,
        }

    # 2. Fast-Path Node: Executes only 1 agent (Grounded Retrieval Agent)
    def fast_retrieval_node(state: AgenticState) -> Dict[str, Any]:
        """Fast-path execution running only 1 agent (Grounded Retrieval Agent)."""
        start_time = time.time()
        agent_name = "retrieval_agent"
        current_agent_name.set(agent_name)
        AGENT_CALLS_TOTAL.labels(agent=agent_name).inc()

        logger.info(f"Fast-path triggered: Executing 1 Agent ({agent_name}) directly for '{state.get('query')}'")

        # Run Grounded Retrieval Agent
        retrieval_res = retrieval_agent.run(state)
        candidates: List[ProductCandidate] = retrieval_res.get("candidates", [])

        duration = time.time() - start_time
        AGENT_LATENCY_SECONDS.labels(agent=agent_name).observe(duration)
        retrieval_latency_ms = round(duration * 1000, 2)

        trace_id = state.get("trace_id", "no-trace-id")
        pipeline_start = state.get("start_time", start_time)
        total_ms = round((time.time() - pipeline_start) * 1000, 1)

        if not candidates:
            no_res = retrieval_res.get("no_results_info") or {}
            reason = no_res.get("reason", "product_not_found")
            msg = no_res.get("message", "No matching products found in the catalog for your query. Try broadening your terms or relaxing filters.")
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
            rec = RecommendationOutput(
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
                execution_time_ms=total_ms,
                agent_latencies={agent_name: retrieval_latency_ms},
                route_type="fast_path",
                router_reason=state.get("router_reason", "Fast path executed (1 agent)."),
                executed_agents=["retrieval_agent"],
            )
            return {"recommendation": rec, "candidates": [], "agent_latencies": {agent_name: retrieval_latency_ms}}

        top_cand = candidates[0]
        top_p = top_cand.product

        # Grounded checklist directly from catalog
        why_selected = [
            EvidenceItem(
                criterion="Catalog Query Match",
                claimed_value=f"Direct keyword match for '{state.get('query', '')}'",
                source_chunk_or_spec=f"metadata.title: {top_p.name} (ASIN: {top_p.product_id})",
                verified=True,
            ),
            EvidenceItem(
                criterion="Catalog Price",
                claimed_value=f"₹{top_p.price_inr:,.2f}",
                source_chunk_or_spec=f"metadata.price: ₹{top_p.price_inr:,.2f}",
                verified=True,
            ),
            EvidenceItem(
                criterion="Customer Satisfaction",
                claimed_value=f"★{top_p.rating:.1f} rating ({top_p.reviews_count} verified ratings)",
                source_chunk_or_spec="Amazon Fashion Verified Feedback",
                verified=True,
            ),
        ]

        # Alternative comparisons
        comparisons = []
        for alt_c in candidates[1:4]:
            alt_p = alt_c.product
            comparisons.append(
                ComparisonItem(
                    product_id=alt_p.product_id,
                    product_name=alt_p.name,
                    brand=alt_p.brand,
                    price_inr=alt_p.price_inr,
                    rating=alt_p.rating,
                    image_url=alt_p.image_url,
                    product_url=alt_p.product_url,
                    key_differentiators=[f"Brand: {alt_p.brand}", f"Price: ₹{alt_p.price_inr:,.2f}"],
                    relative_tradeoff=f"Alternative pick in {alt_p.category}",
                    category=alt_p.category,
                    department=alt_p.specs.get("department", "Unisex") if alt_p.specs else "Unisex",
                    reviews_count=alt_p.reviews_count,
                    specs=alt_p.specs or {},
                )
            )

        # Grounded citations
        citations = [
            CitationItem(
                source_type="Amazon Fashion Catalog (Top Pick)",
                product_id=top_p.product_id,
                title=top_p.name,
                url=top_p.product_url or f"https://www.amazon.com/dp/{top_p.product_id}",
                verification_snippet=f"ASIN: {top_p.product_id} | Store: {top_p.brand} | Price: ₹{top_p.price_inr:,.2f} | Rating: ★{top_p.rating}",
            )
        ]
        if top_p.image_url:
            citations.append(
                CitationItem(
                    source_type="Verified Product Image Media",
                    product_id=top_p.product_id,
                    title=f"{top_p.name} - Product Image",
                    url=top_p.image_url,
                    verification_snippet=f"Image URL: {top_p.image_url}",
                )
            )
        for comp in comparisons:
            citations.append(
                CitationItem(
                    source_type="Comparison Alternative",
                    product_id=comp.product_id,
                    title=comp.product_name,
                    url=comp.product_url or f"https://www.amazon.com/dp/{comp.product_id}",
                    verification_snippet=f"ASIN: {comp.product_id} | Price: ₹{comp.price_inr:,.2f} | Rating: ★{comp.rating}",
                )
            )

        final_verdict = (
            f"⚡ Fast-Path Instant Verdict (1 Agent Executed): Found '{top_p.name}' by {top_p.brand} "
            f"matching query '{state.get('query')}'. Grounded in Amazon Fashion catalog with {top_p.rating}★ customer satisfaction "
            f"at ₹{top_p.price_inr:,.2f}. Cascading Router detected simple browsing intent and bypassed 4 agents to deliver ultra-low latency."
        )

        rec = RecommendationOutput(
            top_recommendation=top_p,
            price_inr=float(top_p.price_inr),
            why_selected=why_selected,
            comparisons=comparisons,
            citations=citations,
            final_verdict=final_verdict,
            trace_id=trace_id,
            execution_time_ms=total_ms,
            agent_latencies={agent_name: retrieval_latency_ms},
            route_type="fast_path",
            router_reason=state.get("router_reason", "Fast path executed (1 agent)."),
            executed_agents=["retrieval_agent"],
            dept_adapted_notice=state.get("dept_adapted_notice"),
        )

        return {
            "candidates": candidates,
            "recommendation": rec,
            "agent_latencies": {agent_name: retrieval_latency_ms},
        }

    # Full path no-results terminal node
    def full_path_no_results_node(state: AgenticState) -> Dict[str, Any]:
        """Handles structured empty results in full-path without calling downstream agents."""
        start_time = state.get("start_time", time.time())
        total_ms = round((time.time() - start_time) * 1000, 1)
        trace_id = state.get("trace_id", "no-trace-id")
        latencies = state.get("agent_latencies", {})

        no_res = state.get("no_results_info") or {}
        reason = no_res.get("reason", "product_not_found")
        msg = no_res.get("message", "No matching products found in the catalog for your query. Try broadening your terms or relaxing filters.")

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
        rec = RecommendationOutput(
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
            execution_time_ms=total_ms,
            agent_latencies=latencies,
            route_type="full_path",
            router_reason=state.get("router_reason", "Full path executed (stopped at retrieval due to no matching catalog items)."),
            executed_agents=["intent_agent", "retrieval_agent"],
        )
        return {"recommendation": rec}

    # Conditional router branch condition
    def route_decision(state: AgenticState) -> str:
        return state.get("route_type", "fast_path")

    def after_retrieval_condition(state: AgenticState) -> str:
        candidates = state.get("candidates", [])
        if not candidates:
            return "no_results"
        return "has_results"

    # Initialize StateGraph
    workflow = StateGraph(AgenticState)

    # Register Nodes
    workflow.add_node("router", router_node)
    workflow.add_node("fast_retrieval_agent", fast_retrieval_node)
    workflow.add_node("intent_agent", intent_agent.run)
    workflow.add_node("retrieval_agent", retrieval_agent.run)
    workflow.add_node("no_results_node", full_path_no_results_node)
    workflow.add_node("review_agent", review_agent.run)
    workflow.add_node("comparison_agent", comparison_agent.run)
    workflow.add_node("explanation_agent", explanation_agent.run)

    # Set Entry Point to Cascading Router
    workflow.set_entry_point("router")

    # Conditional Dispatch:
    # - "fast_path" -> 1 agent ("fast_retrieval_agent") -> END
    # - "full_path" -> 5 agents ("intent_agent" -> ... -> "explanation_agent") -> END
    workflow.add_conditional_edges(
        "router",
        route_decision,
        {
            "fast_path": "fast_retrieval_agent",
            "full_path": "intent_agent",
        },
    )

    # Fast path terminates immediately after 1 agent
    workflow.add_edge("fast_retrieval_agent", END)

    # Full path chain with conditional stop on empty candidates
    workflow.add_edge("intent_agent", "retrieval_agent")
    workflow.add_conditional_edges(
        "retrieval_agent",
        after_retrieval_condition,
        {
            "no_results": "no_results_node",
            "has_results": "review_agent",
        },
    )
    workflow.add_edge("no_results_node", END)
    workflow.add_edge("review_agent", "comparison_agent")
    workflow.add_edge("comparison_agent", "explanation_agent")
    workflow.add_edge("explanation_agent", END)

    return workflow.compile()
