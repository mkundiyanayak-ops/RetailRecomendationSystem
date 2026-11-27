"""Tests for Chroma vector store and HybridRetriever."""
from rag.retriever import HybridRetriever
from rag.vector_store import ChromaVectorStore
from schemas.intent import UserIntent


def test_vector_store_upsert_and_count(seeded_vector_store: ChromaVectorStore):
    assert seeded_vector_store.count_products() >= 5
    assert seeded_vector_store.count_reviews() >= 5


def test_hybrid_retriever_query(test_retriever: HybridRetriever):
    intent = UserIntent(raw_query="cushioned crew socks", category="Socks & Hosiery", budget_inr=35.0)
    candidates = test_retriever.retrieve_candidates(intent=intent, top_k=2)
    assert len(candidates) > 0
    assert candidates[0].product.product_id != ""


def test_retriever_fetch_reviews(test_retriever: HybridRetriever):
    reviews = test_retriever.get_reviews_for_product("B08BHN9PK5", max_reviews=3)
    assert len(reviews) > 0
    assert reviews[0].rating >= 1.0
