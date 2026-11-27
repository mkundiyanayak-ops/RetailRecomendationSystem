"""Pytest configuration and test fixtures."""
import os
import shutil
import pytest
from llm.mock_client import MockLLMClient
from rag.retriever import HybridRetriever
from rag.vector_store import ChromaVectorStore
from schemas.product import ProductSpec
from schemas.review import ReviewItem

TEST_CHROMA_DIR = os.path.join(os.path.dirname(__file__), "test_chroma_db")

MOCK_PRODUCTS = [
    {
        "product_id": "B08BHN9PK5",
        "name": "YUEDGE 5 Pairs Men's Moisture Control Cushioned Dry Fit Casual Athletic Crew Socks",
        "brand": "GiveGift",
        "category": "Socks & Hosiery",
        "price_inr": 29.99,
        "list_price_inr": 37.49,
        "rating": 4.6,
        "reviews_count": 16,
        "description": "5 pairs of moisture wicking breathable athletic crew socks with arch support.",
        "specs": {"material": "Cotton/Polyester Blend", "department": "Men"},
        "is_best_seller": False,
    },
    {
        "product_id": "B08R39MRDW",
        "name": "DouBCQ Women's Palazzo Lounge Wide Leg Casual Flowy Pants",
        "brand": "DouBCQ",
        "category": "Pants & Leggings",
        "price_inr": 29.00,
        "list_price_inr": 36.25,
        "rating": 4.1,
        "reviews_count": 7,
        "description": "Casual flowy wide leg palazzo lounge pants with pockets.",
        "specs": {"material": "Polyester/Spandex", "department": "Women"},
        "is_best_seller": False,
    },
    {
        "product_id": "B077KJHCJ4",
        "name": "Pastel by Vivienne Honey Vanilla Girls' Trapeze Dress with Removable Label",
        "brand": "Pastel by Vivienne",
        "category": "Dresses & Jumpsuits",
        "price_inr": 39.99,
        "list_price_inr": 49.99,
        "rating": 4.3,
        "reviews_count": 11,
        "description": "Girls soft sleeveless trapeze party dress with flowy hemline.",
        "specs": {"material": "Cotton Blend", "department": "Girls"},
        "is_best_seller": False,
    },
    {
        "product_id": "B0811M2JG9",
        "name": "Mento Streamtail Comfort Beach Sandals Thong Flip Flops",
        "brand": "Guy Harvey",
        "category": "Shoes & Footwear",
        "price_inr": 29.81,
        "list_price_inr": 37.26,
        "rating": 4.0,
        "reviews_count": 14,
        "description": "Thong beach sandals with high density comfort foam footbed.",
        "specs": {"material": "Rubber/Foam", "department": "Women"},
        "is_best_seller": False,
    },
    {
        "product_id": "B07SB2892S",
        "name": "RONNOX Women's 3-Pairs Bright Colored Calf Compression Tube Sleeves",
        "brand": "RONNOX",
        "category": "Socks & Hosiery",
        "price_inr": 17.99,
        "list_price_inr": 22.49,
        "rating": 4.3,
        "reviews_count": 3032,
        "description": "Graduated compression athletic calf sleeves for running and recovery.",
        "specs": {"material": "Nylon/Spandex", "department": "Women"},
        "is_best_seller": True,
    },
]

MOCK_REVIEWS = [
    {
        "review_id": "rev-1",
        "product_id": "B08BHN9PK5",
        "rating": 5.0,
        "title": "Super comfortable socks",
        "text": "These socks keep my feet completely dry during workouts and gym training. Great cushioning.",
        "username": "Alex",
        "helpful_votes": 3,
        "verified_purchase": True,
    },
    {
        "review_id": "rev-2",
        "product_id": "B08R39MRDW",
        "rating": 4.0,
        "title": "Great lounge pants",
        "text": "Very soft and breathable fabric. Perfect for lounging at home.",
        "username": "Sarah",
        "helpful_votes": 2,
        "verified_purchase": True,
    },
    {
        "review_id": "rev-3",
        "product_id": "B077KJHCJ4",
        "rating": 4.5,
        "title": "Lovely dress",
        "text": "My daughter loves this dress! Very cute and comfy.",
        "username": "Emily",
        "helpful_votes": 1,
        "verified_purchase": True,
    },
    {
        "review_id": "rev-4",
        "product_id": "B0811M2JG9",
        "rating": 4.0,
        "title": "Good beach sandals",
        "text": "Comfy sole and great colors. Wore all summer at the beach.",
        "username": "David",
        "helpful_votes": 1,
        "verified_purchase": True,
    },
    {
        "review_id": "rev-5",
        "product_id": "B07SB2892S",
        "rating": 4.5,
        "title": "Excellent compression",
        "text": "Helped significantly with calf cramps while running. Stays up nicely.",
        "username": "Jessica",
        "helpful_votes": 8,
        "verified_purchase": True,
    },
]


@pytest.fixture(scope="session")
def mock_llm():
    """Returns a deterministic Mock LLM client."""
    return MockLLMClient()


@pytest.fixture(scope="session")
def seeded_vector_store():
    """Initializes and seeds a temporary Chroma vector store for testing."""
    if os.path.exists(TEST_CHROMA_DIR):
        shutil.rmtree(TEST_CHROMA_DIR, ignore_errors=True)

    vs = ChromaVectorStore(persist_dir=TEST_CHROMA_DIR)
    products = [ProductSpec.model_validate(p) for p in MOCK_PRODUCTS]
    reviews = [ReviewItem.model_validate(r) for r in MOCK_REVIEWS]
    vs.add_products(products)
    vs.add_reviews(reviews)

    yield vs

    if os.path.exists(TEST_CHROMA_DIR):
        shutil.rmtree(TEST_CHROMA_DIR, ignore_errors=True)


@pytest.fixture(scope="session")
def test_retriever(seeded_vector_store):
    """Returns a HybridRetriever backed by seeded test vector store."""
    return HybridRetriever(vector_store=seeded_vector_store)
