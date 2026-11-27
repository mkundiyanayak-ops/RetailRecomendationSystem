"""Tests for recommendation core TF-IDF, category filtering, and availability detection."""
import re
import pytest
from models.recommendation_core import get_recommendation_engine, reset_recommendation_engine
from schemas.intent import detect_non_fashion_query, extract_item_type_from_query


@pytest.fixture(autouse=True)
def clean_engine_state():
    """Ensure engine state is clean and no-results info is reset between tests."""
    engine = get_recommendation_engine()
    engine.last_no_results_info = None
    engine.last_dept_adapted_notice = None
    if engine.sample_limit != 50000:
        reset_recommendation_engine()
    yield
    engine.last_no_results_info = None
    engine.last_dept_adapted_notice = None
    if engine.sample_limit != 50000:
        reset_recommendation_engine()


def test_recommendation_engine_retrieval():
    engine = get_recommendation_engine()
    results = engine.recommend(
        category="Socks & Hosiery",
        budget=500.0,
        query_text="men cushioned athletic crew socks",
        top_k=3,
    )
    assert len(results) > 0
    assert results[0]["rank"] == 1
    assert "factors" in results[0]
    assert results[0]["price"] <= 500.0 * 1.05


def test_category_availability_detection_non_fashion():
    """Verifies that non-fashion category queries return empty with category_unavailable status."""
    engine = get_recommendation_engine()
    results = engine.recommend(query_text="buy iPhone 15 pro max 256gb")
    assert len(results) == 0
    assert engine.last_no_results_info is not None
    assert engine.last_no_results_info["reason"] == "category_unavailable"
    assert "iphone" in engine.last_no_results_info["message"].lower()
    assert len(engine.last_no_results_info["suggestions"]) > 0


def test_category_availability_nonexistent_category():
    """Verifies that non-existent fashion categories return category_unavailable."""
    engine = get_recommendation_engine()
    results = engine.recommend(category="Automotive & Power Tools")
    assert len(results) == 0
    assert engine.last_no_results_info is not None
    assert engine.last_no_results_info["reason"] == "category_unavailable"


def test_unavailable_product_query():
    """Verifies that completely unavailable query terms return product_not_found."""
    engine = get_recommendation_engine()
    results = engine.recommend(query_text="spacesuit astronaut extravehicular life support")
    assert len(results) == 0
    assert engine.last_no_results_info is not None
    assert engine.last_no_results_info["reason"] == "product_not_found"


def test_budget_mismatch_unavailable_detection():
    """Verifies that queries with unrealistically low budgets trigger budget_mismatch."""
    engine = get_recommendation_engine()
    results = engine.recommend(
        category="Dresses & Jumpsuits",
        budget=20.0,
        query_text="women party maxi dress",
    )
    assert len(results) == 0
    assert engine.last_no_results_info is not None
    assert engine.last_no_results_info["reason"] == "budget_mismatch"
    assert "starts at" in engine.last_no_results_info["message"]


def test_strict_category_filtering_shoes_vs_socks():
    """Verifies that shoes searches strictly exclude socks, and socks searches strictly exclude shoes."""
    engine = get_recommendation_engine()
    
    # 1. Shoes query must never recommend socks
    shoe_results = engine.recommend(
        query_text="men running shoes sneakers",
        top_k=5,
    )
    assert len(shoe_results) > 0
    for r in shoe_results:
        assert r["item_type"] != "socks"
        assert r["category_name"] != "Socks & Hosiery"
        assert "sock" not in r["title"].lower().split()

    # 2. Socks query must never recommend shoes
    sock_results = engine.recommend(
        query_text="men athletic crew socks",
        top_k=5,
    )
    assert len(sock_results) > 0
    for r in sock_results:
        assert r["item_type"] not in ["shoes", "sneakers", "boots", "sandals"]
        assert r["category_name"] != "Shoes & Footwear"


def test_strict_shirt_filtering_purges_tshirts():
    """Verifies that formal/dress shirt searches strictly filter out casual t-shirts and tees."""
    engine = get_recommendation_engine()
    results = engine.recommend(
        query_text="men formal button down dress shirt for office",
        top_k=5,
    )
    assert len(results) > 0
    for r in results:
        title_low = r["title"].lower()
        assert r["item_type"] not in ["t-shirt", "tank", "nightwear"]
        assert "t-shirt" not in title_low
        assert "graphic tee" not in title_low


def test_automotive_diesel_engine_unavailable():
    """Verifies that automotive and heavy engine queries return category_unavailable."""
    engine = get_recommendation_engine()
    results = engine.recommend(query_text="heavy duty automotive diesel engine turbocharger")
    assert len(results) == 0
    assert engine.last_no_results_info is not None
    assert engine.last_no_results_info["reason"] == "category_unavailable"


def test_strict_ring_filtering_prioritizes_rings():
    """Verifies that ring searches return rings rather than other jewelry items."""
    engine = get_recommendation_engine()
    results = engine.recommend(query_text="women gold plated wedding band stackable ring", top_k=3)
    assert len(results) > 0
    for r in results:
        title_low = r["title"].lower()
        item_type = r.get("item_type", "")
        # Precise ring / wedding-band matching (replaces broad 'band')
        is_ring_match = bool(
            re.search(r"\b(ring|rings|wedding band|wedding bands|stackable ring|stackable rings|band ring|band rings)\b", title_low)
            or item_type == "ring"
        )
        assert is_ring_match, f"Expected ring match in '{title_low}', but not found."
        # Unrelated jewelry items must never be returned
        assert not re.search(r"\b(earring|earrings|necklace|necklaces|bracelet|bracelets|watch|watches)\b", title_low)
        assert item_type not in ["earrings", "necklace", "bracelet", "watch"]


def test_ring_intent_extraction():
    """Verifies that specific ring queries extract 'ring' rather than generic 'jewelry'."""
    assert extract_item_type_from_query("gold wedding ring") == "ring"
    assert extract_item_type_from_query("women gold plated wedding band stackable ring") == "ring"
    assert extract_item_type_from_query("men titanium wedding band") == "ring"


def test_earrings_and_necklace_intent_extraction():
    """Verifies that diamond earrings and silver necklace extract specific types rather than generic jewelry."""
    assert extract_item_type_from_query("diamond earrings") == "earrings"
    assert extract_item_type_from_query("women hoop earrings") == "earrings"
    assert extract_item_type_from_query("silver necklace") == "necklace"
    assert extract_item_type_from_query("gold pendant necklace") == "necklace"
    assert extract_item_type_from_query("tennis bracelet") == "bracelet"


def test_bike_shorts_not_rejected_as_non_fashion():
    """Verifies that valid apparel queries containing 'bike' like 'bike shorts' are not rejected as non-fashion."""
    assert detect_non_fashion_query("women high waist bike shorts") is None
    assert detect_non_fashion_query("men cycling jersey") is None
    assert detect_non_fashion_query("leather biker jacket") is None
    # Whereas actual non-fashion vehicles are rejected
    assert detect_non_fashion_query("mountain bike 21 speed") is not None


def test_ring_search_never_returns_unrelated_jewelry():
    """Verifies that ring searches never return earrings, necklaces, bracelets, or watches."""
    engine = get_recommendation_engine()
    results = engine.recommend(query_text="women gold ring", top_k=5)
    assert len(results) > 0
    for r in results:
        title_low = r["title"].lower()
        item_type = r.get("item_type", "")
        assert not re.search(r"\b(earring|earrings|necklace|necklaces|bracelet|bracelets|watch|watches)\b", title_low)
        assert item_type not in ["earrings", "necklace", "bracelet", "watch"]
        is_ring = bool(
            re.search(r"\b(ring|rings|wedding band|wedding bands|stackable ring|stackable rings|band ring|band rings)\b", title_low)
            or item_type == "ring"
        )
        assert is_ring, f"Expected ring match in '{title_low}', but found unrelated product."


