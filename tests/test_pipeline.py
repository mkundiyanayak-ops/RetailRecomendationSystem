"""Integration tests for the LangGraph 5-agent pipeline."""
import pytest
from pipeline.runner import RetailRecommendationPipeline


def test_pipeline_end_to_end(seeded_vector_store, mock_llm):
    pipeline = RetailRecommendationPipeline(
        llm_client=mock_llm,
        vector_store=seeded_vector_store,
        use_amazon_core=False,
    )
    rec = pipeline.run(query="comfortable men's moisture control athletic crew socks under $35")
    assert rec is not None
    assert rec.top_recommendation is not None
    assert rec.price_inr <= 36.75  # tolerance limit
    assert rec.final_verdict != ""
    assert rec.trace_id != ""
    assert rec.execution_time_ms > 0


def test_pipeline_non_fashion_query_availability(mock_llm):
    """Verifies that non-fashion category queries return is_available=False with clear reason."""
    pipeline = RetailRecommendationPipeline(llm_client=mock_llm)
    rec = pipeline.run(query="buy iPhone 15 pro max")
    assert rec.is_available is False
    assert rec.no_results_reason == "category_unavailable"
    assert rec.top_recommendation.product_id == "NONE"
    assert len(rec.suggested_categories) > 0
    assert "iphone" in rec.final_verdict.lower() or "iphone" in rec.no_results_message.lower()


def test_pipeline_impossible_budget_availability(mock_llm):
    """Verifies that queries with budget too low return budget_mismatch with minimum catalog price."""
    pipeline = RetailRecommendationPipeline(llm_client=mock_llm)
    rec = pipeline.run(query="women party dress under ₹15")
    assert rec.is_available is False
    assert rec.no_results_reason == "budget_mismatch"
    assert rec.top_recommendation.product_id == "NONE"
    assert "starts at" in rec.final_verdict or "starts at" in rec.no_results_message
