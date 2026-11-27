"""Unit and integration tests for the Cascading Router and dynamic path dispatch."""
import pytest
from pipeline.router import classify_query_complexity
from pipeline.runner import RetailRecommendationPipeline


def test_cascading_router_simple_queries():
    """Verify that simple browsing queries are routed to fast_path with 1 agent."""
    simple_samples = [
        "show me shoes",
        "browse shirts",
        "find jackets",
        "list dresses",
        "shoes",
        "black sneakers",
    ]
    for q in simple_samples:
        decision = classify_query_complexity(q)
        assert decision.route == "fast_path", f"Expected fast_path for query '{q}', got '{decision.route}'"
        assert decision.executed_agents == ["retrieval_agent"], f"Expected only 1 agent for '{q}'"
        assert len(decision.executed_agents) == 1


def test_cascading_router_complex_queries():
    """Verify that constrained, comparative, and technical queries are routed to full_path with 5 agents."""
    complex_samples = [
        "best running shoes for marathon under ₹5k",
        "compare cotton shirts under 1500 for office",
        "running shoes vs sneakers which is better",
        "breathable workout t-shirt for gym below 800",
        "girls vintage floral party dress under 1200 inr",
    ]
    for q in complex_samples:
        decision = classify_query_complexity(q)
        assert decision.route == "full_path", f"Expected full_path for query '{q}', got '{decision.route}'"
        assert len(decision.executed_agents) == 5
        assert "intent_agent" in decision.executed_agents
        assert "retrieval_agent" in decision.executed_agents
        assert "review_agent" in decision.executed_agents
        assert "comparison_agent" in decision.executed_agents
        assert "explanation_agent" in decision.executed_agents


def test_cascading_router_multimodal_image():
    """Verify that queries with attached images route to full multi-agent path."""
    decision = classify_query_complexity("shoes", image_base64="data:image/jpeg;base64,abc123")
    assert decision.route == "full_path"
    assert len(decision.executed_agents) == 5
    assert "multimodal_image_attached" in decision.signals_detected


def test_pipeline_cascading_execution(seeded_vector_store, mock_llm):
    """Verify end-to-end execution of both fast path (1 agent) and full path (5 agents) via pipeline."""
    pipeline = RetailRecommendationPipeline(
        llm_client=mock_llm,
        vector_store=seeded_vector_store,
        use_amazon_core=False,
    )

    # 1. Test Fast Path (1 Agent Executed)
    fast_rec = pipeline.run(query="show me shoes")
    assert fast_rec.route_type == "fast_path"
    assert fast_rec.executed_agents == ["retrieval_agent"]
    assert "retrieval_agent" in fast_rec.agent_latencies
    # Intent, Review, Comparison, and Explanation are not executed
    assert "intent_agent" not in fast_rec.agent_latencies
    assert "review_agent" not in fast_rec.agent_latencies

    # 2. Test Full Path (5 Agents Executed)
    full_rec = pipeline.run(query="best running shoes for marathon under ₹5k")
    assert full_rec.route_type == "full_path"
    assert len(full_rec.executed_agents) == 5
    assert "intent_agent" in full_rec.agent_latencies
    assert "retrieval_agent" in full_rec.agent_latencies
    assert "review_agent" in full_rec.agent_latencies
    assert "comparison_agent" in full_rec.agent_latencies
    assert "explanation_agent" in full_rec.agent_latencies
