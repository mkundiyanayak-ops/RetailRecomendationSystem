"""Unit tests for the 5 agents."""
import pytest
from agents.intent_agent import IntentAgent
from agents.retrieval_agent import RetrievalAgent
from agents.review_agent import ReviewAgent
from agents.comparison_agent import ComparisonAgent
from agents.explanation_agent import ExplanationAgent
from schemas.intent import UserIntent
from schemas.product import ProductCandidate, ProductSpec
from schemas.state import AgenticState


def test_intent_agent_extraction(mock_llm):
    agent = IntentAgent(llm_client=mock_llm)
    state: AgenticState = {"query": "men moisture control athletic socks under $30"}
    output = agent.run(state)
    intent = output.get("intent")
    assert intent is not None
    assert intent.budget_inr == 30.0
    assert intent.category == "Socks & Hosiery"
    assert intent.department == "Men"


def test_retrieval_agent_execution(test_retriever):
    agent = RetrievalAgent(retriever=test_retriever, use_amazon_core=False)
    intent = UserIntent(raw_query="socks", category="Socks & Hosiery", budget_inr=35.0)
    state: AgenticState = {"intent": intent}
    output = agent.run(state)
    candidates = output.get("candidates", [])
    assert len(candidates) > 0
    assert all(isinstance(c, ProductCandidate) for c in candidates)


def test_review_agent_execution(test_retriever, mock_llm):
    agent = ReviewAgent(retriever=test_retriever, llm_client=mock_llm)
    product = ProductSpec(
        product_id="B08BHN9PK5",
        name="Test Socks",
        brand="GiveGift",
        price_inr=29.99,
        category="Socks & Hosiery",
        rating=4.6,
        reviews_count=16,
    )
    cand = ProductCandidate(product=product)
    state: AgenticState = {"candidates": [cand]}
    output = agent.run(state)
    summaries = output.get("review_summaries", {})
    assert "B08BHN9PK5" in summaries
    assert summaries["B08BHN9PK5"].average_sentiment_score > 0.5


def test_comparison_agent_execution():
    agent = ComparisonAgent()
    p1 = ProductSpec(product_id="P1", name="Socks A", brand="BrandA", price_inr=20.0, category="Socks", rating=4.5)
    p2 = ProductSpec(product_id="P2", name="Socks B", brand="BrandB", price_inr=15.0, category="Socks", rating=4.0)
    c1 = ProductCandidate(product=p1)
    c2 = ProductCandidate(product=p2)
    state: AgenticState = {"candidates": [c1, c2]}
    output = agent.run(state)
    matrix = output.get("comparison_matrix", [])
    assert len(matrix) == 1
    assert matrix[0].product_id == "P2"
    assert "₹5.00 lower price" in matrix[0].key_differentiators[0]


def test_explanation_agent_execution(mock_llm):
    agent = ExplanationAgent(llm_client=mock_llm)
    p = ProductSpec(product_id="P1", name="Socks A", brand="BrandA", price_inr=20.0, category="Socks", rating=4.5)
    cand = ProductCandidate(product=p)
    state: AgenticState = {"candidates": [cand], "trace_id": "test-trace"}
    output = agent.run(state)
    rec = output.get("recommendation")
    assert rec is not None
    assert rec.price_inr == 20.0
    assert rec.trace_id == "test-trace"
    assert len(rec.why_selected) > 0
