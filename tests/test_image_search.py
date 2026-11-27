"""Comprehensive unit and integration tests for multimodal image search in Alexa Fashion AI."""
import base64
import io
import pytest
from PIL import Image
from starlette.testclient import TestClient

from agents.image_stub import (
    InvalidImageError,
    VisionConfigurationError,
    extract_bytes_and_mime,
    parse_image_intent,
    validate_image_bytes,
)
from agents.intent_agent import IntentAgent
from agents.retrieval_agent import RetrievalAgent
from llm.mock_client import MockLLMClient
from pipeline.conversational import ConversationalSession
from pipeline.runner import RetailRecommendationPipeline
from schemas.intent import UserIntent
from schemas.product import ProductCandidate, ProductSpec
from schemas.state import AgenticState
from server import app


def create_test_image_bytes(color=(0, 0, 0), format="PNG", size=(60, 60)) -> bytes:
    """Creates a valid in-memory test image."""
    buf = io.BytesIO()
    img = Image.new("RGB", size, color=color)
    img.save(buf, format=format)
    return buf.getvalue()


def create_test_image_base64(color=(0, 0, 0), format="PNG") -> str:
    """Creates a valid base64 data URL test image."""
    b = create_test_image_bytes(color=color, format=format)
    return f"data:image/{format.lower()};base64,{base64.b64encode(b).decode('utf-8')}"


# ==============================================================================
# 1. Image-Only Search Test
# ==============================================================================
def test_image_only_search(test_retriever):
    """Test 1: User uploads an image without entering text."""
    mock_llm = MockLLMClient()
    mock_llm.set_mock_vision_response({
        "category": "Shoes & Footwear",
        "item_type": "sandals",
        "department": "Women",
        "dominant_colors": ["Black"],
        "dominant_color": "Black",
        "pattern": "Solid",
        "style": "Comfort beach sandals thong flip flops",
        "clothing_characteristics": ["cushioned footbed", "slip-on", "water-resistant"],
        "occasion": "Casual Daily Wear",
        "visual_search_query": "women black comfort beach sandals flip flops",
    })

    img_b64 = create_test_image_base64()
    pipeline = RetailRecommendationPipeline(
        llm_client=mock_llm,
        retriever=test_retriever,
        use_amazon_core=False,
    )

    rec = pipeline.run(query="", image_base64=img_b64)
    assert rec is not None
    assert rec.top_recommendation is not None
    assert rec.top_recommendation.product_id != "NONE"
    assert "Shoes & Footwear" in rec.top_recommendation.category or "Sandals" in rec.top_recommendation.name or "Mento" in rec.top_recommendation.name
    assert rec.route_type == "full_path"
    assert len(rec.why_selected) > 0


# ==============================================================================
# 2. Image + Text Search Test
# ==============================================================================
def test_image_plus_text_search(test_retriever):
    """Test 2: Combined image and text query."""
    mock_llm = MockLLMClient()
    mock_llm.set_mock_vision_response({
        "category": "Socks & Hosiery",
        "item_type": "socks",
        "department": "Men",
        "dominant_colors": ["White"],
        "dominant_color": "White",
        "pattern": "Solid",
        "style": "Athletic crew socks",
        "clothing_characteristics": ["cushioned sole", "breathable dry-fit"],
        "occasion": "Athletic & Gym",
        "visual_search_query": "athletic crew socks",
    })

    img_b64 = create_test_image_base64()
    pipeline = RetailRecommendationPipeline(
        llm_client=mock_llm,
        retriever=test_retriever,
        use_amazon_core=False,
    )

    # User refines with text: specifies budget under $35 and department Men
    query = "Find similar moisture control socks under $35 for Men in black"
    rec = pipeline.run(query=query, image_base64=img_b64)
    assert rec is not None
    assert rec.top_recommendation.product_id in ["B08BHN9PK5", "B07SB2892S"]
    assert rec.price_inr <= 35.0 * 1.05


# ==============================================================================
# 3. Propagation of Image-Derived Attributes to Retrieval
# ==============================================================================
def test_image_attribute_propagation_to_retrieval(test_retriever):
    """Test 3: Correct propagation of image-derived attributes from Agent 1 to Agent 2."""
    mock_llm = MockLLMClient()
    mock_llm.set_mock_vision_response({
        "category": "Dresses & Jumpsuits",
        "item_type": "dress",
        "department": "Girls",
        "dominant_colors": ["Pastel", "Vanilla"],
        "dominant_color": "Vanilla",
        "pattern": "Solid",
        "style": "Girls trapeze dress with flowy hemline",
        "clothing_characteristics": ["sleeveless", "soft cotton blend"],
        "occasion": "Party & Formal",
        "visual_search_query": "girls trapeze dress pastel",
    })

    img_b64 = create_test_image_base64()
    agent1 = IntentAgent(llm_client=mock_llm)
    state: AgenticState = {"query": "", "image_base64": img_b64}
    res1 = agent1.run(state)
    intent: UserIntent = res1["intent"]

    assert intent.category == "Dresses & Jumpsuits"
    assert intent.item_type == "dress"
    assert intent.spec_requirements.color == "Vanilla"
    assert intent.image_features is not None

    agent2 = RetrievalAgent(retriever=test_retriever, use_amazon_core=False)
    state2: AgenticState = {"intent": intent, "query": intent.raw_query}
    res2 = agent2.run(state2)
    candidates = res2["candidates"]
    assert len(candidates) > 0
    top_cand = candidates[0]
    assert top_cand.product.product_id == "B077KJHCJ4"
    assert any("Visual Color" in m for m in top_cand.matched_criteria)


# ==============================================================================
# 4. User Text Constraints Respected in Combined Searches
# ==============================================================================
def test_user_text_constraints_respected_in_combined_searches():
    """Test 4: User text constraints override / refine visual attributes."""
    mock_llm = MockLLMClient()
    # Image has red dress
    mock_llm.set_mock_vision_response({
        "category": "Dresses & Jumpsuits",
        "item_type": "dress",
        "department": "Women",
        "dominant_colors": ["Red"],
        "dominant_color": "Red",
        "pattern": "Solid",
        "style": "Sleeveless party dress",
        "clothing_characteristics": ["midi length"],
        "occasion": "Party & Formal",
        "visual_search_query": "red party dress",
    })

    img_b64 = create_test_image_base64()
    agent = IntentAgent(llm_client=mock_llm)
    # User explicitly asks for black and budget under 1500 for Men
    query = "Find similar dress under 1500 in black for Women"
    state: AgenticState = {"query": query, "image_base64": img_b64}
    res = agent.run(state)
    intent = res["intent"]

    assert intent.budget_inr == 1500.0
    assert intent.spec_requirements.color == "Black"  # Text color overrides visual Red!
    assert intent.department == "Women"
    assert intent.image_features["dominant_color"] == "Red"  # Raw visual preserved in metadata


# ==============================================================================
# 5. Invalid and Oversized Image Rejection
# ==============================================================================
def test_invalid_and_oversized_image_rejection():
    """Test 5: Rejection of corrupted image and oversized payloads."""
    # Corrupted bytes
    corrupt_bytes = b"this is not a valid image payload at all"
    is_valid, _, err = validate_image_bytes(corrupt_bytes)
    assert not is_valid
    assert "Corrupted or invalid" in err or "cannot identify" in err

    # Oversized payload (> 10 MB limit)
    oversized_bytes = b"x" * (11 * 1024 * 1024)
    is_valid_size, _, size_err = validate_image_bytes(oversized_bytes)
    assert not is_valid_size
    assert "exceeds maximum allowed limit" in size_err

    # Unsupported format (e.g. BMP)
    bmp_buf = io.BytesIO()
    Image.new("RGB", (10, 10)).save(bmp_buf, format="BMP")
    is_valid_fmt, _, fmt_err = validate_image_bytes(bmp_buf.getvalue())
    assert not is_valid_fmt
    assert "Unsupported image format" in fmt_err

    # Expect InvalidImageError on parse
    with pytest.raises(InvalidImageError):
        parse_image_intent(image_base64="data:image/jpeg;base64,bm90X2FuX2ltYWdl")


# ==============================================================================
# 6. Missing Vision-Provider Configuration
# ==============================================================================
def test_missing_vision_provider_configuration():
    """Test 6: Graceful error when no vision-capable model is configured."""
    mock_llm = MockLLMClient()
    mock_llm.set_vision_enabled(False)  # Simulate disabled/missing vision credentials

    img_b64 = create_test_image_base64()
    with pytest.raises(VisionConfigurationError) as exc_info:
        parse_image_intent(image_base64=img_b64, llm_client=mock_llm, raise_on_config_error=True)

    assert "No vision-capable model" in str(exc_info.value) or "Vision provider is not configured" in str(exc_info.value)


# ==============================================================================
# 7. Empty Catalog Results Handled Gracefully
# ==============================================================================
def test_empty_catalog_results_handled_gracefully():
    """Test 7: When catalog yields no results, pipeline and conversational handle it without crashing."""
    class EmptyRetriever:
        def retrieve_candidates(self, intent, top_k=5):
            return []
        def get_reviews_for_product(self, product_id, max_reviews=3):
            return []

    mock_llm = MockLLMClient()
    pipeline = RetailRecommendationPipeline(
        llm_client=mock_llm,
        retriever=EmptyRetriever(),
        use_amazon_core=False,
    )

    img_b64 = create_test_image_base64()
    rec = pipeline.run(query="", image_base64=img_b64)
    assert rec is not None
    assert rec.top_recommendation.product_id == "NONE"
    assert "No grounded products" in rec.final_verdict or "No matching" in rec.top_recommendation.name


# ==============================================================================
# 8. Correct Product IDs and Grounded Catalog Metadata
# ==============================================================================
def test_grounded_catalog_metadata(test_retriever):
    """Test 8: Ensures recommendations return actual catalog products and never invent IDs or prices."""
    from tests.conftest import MOCK_PRODUCTS
    known_asins = {p["product_id"] for p in MOCK_PRODUCTS}

    mock_llm = MockLLMClient()
    pipeline = RetailRecommendationPipeline(
        llm_client=mock_llm,
        retriever=test_retriever,
        use_amazon_core=False,
    )

    img_b64 = create_test_image_base64()
    rec = pipeline.run(query="athletic socks", image_base64=img_b64)

    assert rec.top_recommendation.product_id in known_asins
    assert rec.top_recommendation.price_inr > 0.0
    for comp in rec.comparisons:
        assert comp.product_id in known_asins


# ==============================================================================
# 9. Existing Text-Only Search Remaining Unchanged
# ==============================================================================
def test_existing_text_only_search_unchanged(test_retriever):
    """Test 9: Existing text-only searches work identically without regression."""
    mock_llm = MockLLMClient()
    pipeline = RetailRecommendationPipeline(
        llm_client=mock_llm,
        retriever=test_retriever,
        use_amazon_core=False,
    )

    rec = pipeline.run(query="men moisture control athletic socks under $30")
    assert rec is not None
    assert rec.top_recommendation.product_id == "B08BHN9PK5"
    assert rec.price_inr == 29.99
    assert rec.top_recommendation.rating == 4.6
    assert rec.route_type == "full_path"


# ==============================================================================
# 10. API Chat Endpoints: Multipart Form-Data and JSON
# ==============================================================================
def test_api_chat_endpoints():
    """Test 10: Tests both /chat and /api/chat with JSON, Multipart, image-only, text-only, and combined."""
    client = TestClient(app)

    # Text-only JSON
    r1 = client.post("/chat", json={"message": "casual socks", "session_id": "test_sess_1", "provider": "mock"})
    assert r1.status_code == 200
    assert "session_id" in r1.json()
    assert len(r1.json()["reply"]) > 0

    # Image-only Multipart Form Data via /api/chat
    img_bytes = create_test_image_bytes()
    r2 = client.post(
        "/api/chat",
        data={"session_id": "test_sess_2", "provider": "mock"},
        files={"image": ("test_shoes.png", img_bytes, "image/png")},
    )
    assert r2.status_code == 200
    assert r2.json()["session_id"] == "test_sess_2"
    assert "Amazon Alexa Recommendation" in r2.json()["reply"]

    # Image + Text Multipart Form Data via /chat
    r3 = client.post(
        "/chat",
        data={"query": "find similar sandals under 40", "session_id": "test_sess_3", "provider": "mock"},
        files={"image": ("test_sandals.png", img_bytes, "image/png")},
    )
    assert r3.status_code == 200
    assert r3.json()["session_id"] == "test_sess_3"

    # Missing both query and image -> 400
    r4 = client.post("/api/chat", json={"session_id": "empty_sess", "provider": "mock"})
    assert r4.status_code == 400
    assert "At least one input" in r4.json()["detail"]

    # Invalid image upload -> 400
    r5 = client.post(
        "/api/chat",
        data={"session_id": "bad_img_sess", "provider": "mock"},
        files={"image": ("corrupted.jpg", b"invalid_content", "image/jpeg")},
    )
    assert r5.status_code == 400


# ==============================================================================
# 11. Recommend Endpoints (/recommend and /api/recommend): Multipart & JSON
# ==============================================================================
def test_recommend_endpoints_multipart_and_json():
    """Test 11: Tests both /recommend and /api/recommend with JSON and Multipart Form-Data."""
    client = TestClient(app)
    img_bytes = create_test_image_bytes()
    img_b64 = create_test_image_base64()

    # 1. POST /recommend with JSON (Text-only)
    r1 = client.post("/recommend", json={"query": "athletic socks", "provider": "mock"})
    assert r1.status_code == 200
    assert r1.json()["top_recommendation"]["product_id"] != "NONE"

    # 2. POST /api/recommend with JSON (Image + Text)
    r2 = client.post("/api/recommend", json={"query": "running shoes", "image_base64": img_b64, "provider": "mock"})
    assert r2.status_code == 200
    assert r2.json()["route_type"] == "full_path"

    # 3. POST /recommend with Multipart Form-Data (Image-only)
    r3 = client.post(
        "/recommend",
        data={"provider": "mock"},
        files={"image": ("running_shoe.png", img_bytes, "image/png")},
    )
    assert r3.status_code == 200
    assert r3.json()["route_type"] == "full_path"

    # 4. POST /api/recommend with Multipart Form-Data (Image + Text)
    r4 = client.post(
        "/api/recommend",
        data={"query": "find similar sandals under 40", "provider": "mock"},
        files={"image": ("sandals.png", img_bytes, "image/png")},
    )
    assert r4.status_code == 200
    assert r4.json()["top_recommendation"]["product_id"] != "NONE"

    # 5. Ensure 405 Method Not Allowed does not occur on POST to /recommend or /api/recommend
    assert r1.status_code != 405
    assert r2.status_code != 405
    assert r3.status_code != 405
    assert r4.status_code != 405

