"""Tests for conversational multi-turn session."""
from pipeline.conversational import ConversationalSession


def test_conversational_session(mock_llm, seeded_vector_store):
    session = ConversationalSession(llm_provider="mock", vector_store=seeded_vector_store)
    reply1 = session.process_turn("Need athletic crew socks under $30")
    assert "TOP RECOMMENDATION" in reply1 or "YUEDGE" in reply1 or "Socks" in reply1

    reply2 = session.process_turn("Can you compare with alternatives?")
    assert len(reply2) > 0
