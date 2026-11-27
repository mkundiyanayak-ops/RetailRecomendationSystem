"""Deterministic mock LLM client for ultra-fast, zero-cost offline development and automated testing."""
import json
import re
from typing import Any, Dict, Optional
from llm.base import BaseLLMClient
from observability.logger import get_logger
from schemas.intent import (
    extract_budget_from_query,
    extract_department_from_query,
    extract_item_type_from_query,
)

logger = get_logger("mock_llm")


class MockLLMClient(BaseLLMClient):
    """Provides grounded deterministic heuristic responses without calling external APIs."""

    def __init__(self):
        logger.info("Using deterministic Mock LLM client (zero API cost, fast offline mode)")
        self._mock_vision_response: Optional[Dict[str, Any]] = None
        self._vision_enabled: bool = True

    def set_mock_vision_response(self, response: Optional[Dict[str, Any]]) -> None:
        """Sets an explicit mock response for testing vision pipeline."""
        self._mock_vision_response = response

    def set_vision_enabled(self, enabled: bool) -> None:
        """Enables or disables vision capability for testing missing configuration."""
        self._vision_enabled = enabled

    def generate(
        self,
        prompt: str,
        system_instruction: Optional[str] = None,
        temperature: float = 0.2,
        max_tokens: int = 1024,
    ) -> str:
        p_lower = prompt.lower()
        if "verdict" in p_lower or "explain" in p_lower:
            return "Based on your preferences, this product is the optimal grounded recommendation offering top-tier quality and verified customer satisfaction."
        elif "sentiment" in p_lower or "review" in p_lower:
            return "Customer feedback is predominantly positive, highlighting great build quality, true-to-size fit, and excellent comfort."
        return "Grounded retail recommendation generated successfully."

    def generate_json(
        self,
        prompt: str,
        system_instruction: Optional[str] = None,
        schema: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        p_lower = prompt.lower()
        sys_lower = (system_instruction or "").lower()

        # 1. Intent Extraction
        if "intent" in sys_lower or "extract" in sys_lower or "user query" in p_lower:
            # Extract item type
            item_type = extract_item_type_from_query(p_lower)

            # Extract category
            cat = "Apparel & Fashion"
            if item_type in ["socks"]:
                cat = "Socks & Hosiery"
            elif item_type in ["pants", "jeans", "leggings", "palazzo", "shorts"]:
                cat = "Pants & Leggings"
            elif item_type in ["dress", "jumpsuit"]:
                cat = "Dresses & Jumpsuits"
            elif item_type in ["t-shirt", "shirt", "polo", "hoodie", "sweater"]:
                cat = "Tops & Shirts"
            elif item_type in ["jacket"]:
                cat = "Outerwear & Jackets"
            elif item_type in ["shoes", "sneakers", "sandals", "boots"]:
                cat = "Shoes & Footwear"
            elif item_type in ["watch", "jewelry"]:
                cat = "Jewelry & Watches"
            elif item_type in ["bag"]:
                cat = "Bags & Luggage"
            elif item_type in ["swimwear"]:
                cat = "Swimwear"
            elif item_type in ["underwear"]:
                cat = "Underwear & Sleepwear"

            # Extract department
            dept = extract_department_from_query(p_lower) or "Unisex"

            # Extract purpose / occasion
            purpose = "Casual Daily Wear"
            if re.search(r"\b(gym|running|workout|athletic|sports|training|marathon|fitness|compression)\b", p_lower):
                purpose = "Athletic & Gym"
            elif re.search(r"\b(lounge|sleep|pajama|relax|comfy|flowy)\b", p_lower):
                purpose = "Lounge & Comfort"
            elif re.search(r"\b(party|wedding|prom|cocktail|evening|formal|office|work)\b", p_lower):
                purpose = "Party & Formal"
            elif re.search(r"\b(beach|swim|summer|vacation)\b", p_lower):
                purpose = "Beach & Vacation"

            # Extract budget
            budget = extract_budget_from_query(p_lower)

            # Extract material
            material = None
            if "cotton" in p_lower:
                material = "Cotton"
            elif "denim" in p_lower:
                material = "Denim"
            elif "leather" in p_lower:
                material = "Leather"
            elif "silk" in p_lower:
                material = "Silk"
            elif "linen" in p_lower:
                material = "Linen"
            elif "polyester" in p_lower:
                material = "Polyester"

            return {
                "category": cat,
                "department": dept,
                "item_type": item_type,
                "purpose": purpose,
                "budget_inr": budget,
                "brand_preference": [],
                "spec_requirements": {
                    "department": dept,
                    "occasion": purpose,
                    "material": material or "Cotton/Polyester Blend",
                },
                "confidence_score": 0.95,
            }

        # 2. Review Analysis
        elif "review" in p_lower or "pros" in p_lower:
            return {
                "sentiment_score": 0.88,
                "pros": ["True to size fit", "Soft, durable fabric", "Comfortable for extended wear"],
                "cons": ["Limited color choices in select sizes"],
                "fit_and_comfort": "Fits true to size with comfortable elasticity.",
                "durability_notes": "Maintains shape and stitching through repeated wash cycles.",
            }

        # 3. Explanation Generation
        elif "verdict" in p_lower or "why" in p_lower:
            return {
                "verdict": "This item is the top-ranked recommendation meeting all budget, fit, and category constraints with proven customer satisfaction.",
                "confidence": 0.96,
            }

        return {}

    def supports_vision(self) -> bool:
        return self._vision_enabled

    def analyze_image(
        self,
        prompt: str,
        image_bytes: Optional[bytes] = None,
        image_base64: Optional[str] = None,
        mime_type: str = "image/jpeg",
    ) -> Dict[str, Any]:
        if not self._vision_enabled:
            raise RuntimeError(
                "No vision-capable model is configured. Please configure GEMINI_API_KEY or OPENAI_API_KEY with a vision-compatible model."
            )

        if self._mock_vision_response is not None:
            return self._mock_vision_response.copy()

        detected_color = None
        if image_bytes:
            try:
                from PIL import Image
                import io
                with Image.open(io.BytesIO(image_bytes)) as pil_img:
                    pil_img = pil_img.convert("RGB").resize((40, 40))
                    pixels = list(pil_img.getdata())
                    fg_pixels = [p for p in pixels if not (p[0] > 240 and p[1] > 240 and p[2] > 240)]
                    if not fg_pixels:
                        fg_pixels = pixels
                    avg_r = sum(p[0] for p in fg_pixels) / len(fg_pixels)
                    avg_g = sum(p[1] for p in fg_pixels) / len(fg_pixels)
                    avg_b = sum(p[2] for p in fg_pixels) / len(fg_pixels)
                    if avg_b > avg_r + 15 and avg_b > avg_g:
                        detected_color = "Blue"
                    elif avg_r > avg_b + 20 and avg_r > avg_g + 15:
                        detected_color = "Red"
                    elif avg_g > avg_r + 15 and avg_g > avg_b + 15:
                        detected_color = "Green"
                    elif avg_r > 160 and avg_g > 160 and avg_b > 160:
                        detected_color = "White"
                    elif avg_r < 65 and avg_g < 65 and avg_b < 65:
                        detected_color = "Black"
            except Exception:
                pass

        dom_color = detected_color or "Blue"

        # Extract specific user hints and filename hints, ignoring generic system prompt instructions
        hint_text = ""
        if "Note: Image filename hint is" in prompt:
            hint_text += " " + prompt.split("Note: Image filename hint is")[-1]
        if "User Query:" in prompt:
            hint_text += " " + prompt.split("User Query:")[-1].split("Image Visual")[0]
        h_lower = hint_text.lower()

        if any(w in h_lower for w in ["shoe", "sneaker", "boot", "footwear", "running", "athletic", "trainer", "cleat", "sandal", "slipper"]):
            return {
                "category": "Shoes & Footwear",
                "item_type": "sneakers",
                "department": "Unisex",
                "dominant_colors": [dom_color],
                "dominant_color": dom_color,
                "pattern": "Solid",
                "style": f"{dom_color} athletic running shoes with cushioned footbed",
                "clothing_characteristics": ["breathable mesh upper", "durable rubber traction sole", "lace-up closure"],
                "occasion": "Athletic & Gym",
                "search_query": f"{dom_color.lower()} athletic running shoes sneakers",
            }
        elif any(w in h_lower for w in ["sock", "hosiery"]):
            return {
                "category": "Socks & Hosiery",
                "item_type": "socks",
                "department": "Men",
                "dominant_colors": [dom_color, "Grey"],
                "dominant_color": dom_color,
                "pattern": "Solid",
                "style": "Athletic crew socks with moisture control",
                "clothing_characteristics": ["cushioned sole", "breathable dry-fit", "arch support"],
                "occasion": "Athletic & Gym",
                "search_query": f"men athletic moisture control {dom_color.lower()} crew socks",
            }
        elif any(w in h_lower for w in ["shirt", "tee", "top", "blouse", "polo", "hoodie", "sweater"]):
            return {
                "category": "Tops & Shirts",
                "item_type": "t-shirt",
                "department": "Men",
                "dominant_colors": [dom_color],
                "dominant_color": dom_color,
                "pattern": "Solid",
                "style": f"Casual crewneck cotton {dom_color.lower()} tee",
                "clothing_characteristics": ["breathable cotton", "short sleeve", "regular fit"],
                "occasion": "Casual Daily Wear",
                "search_query": f"men casual cotton t-shirt {dom_color.lower()}",
            }
        elif any(w in h_lower for w in ["pant", "jean", "palazzo", "trouser", "legging", "jogger", "sweatpant", "short"]):
            return {
                "category": "Pants & Leggings",
                "item_type": "pants",
                "department": "Women",
                "dominant_colors": [dom_color],
                "dominant_color": dom_color,
                "pattern": "Solid",
                "style": f"Wide leg casual flowy {dom_color.lower()} lounge pants",
                "clothing_characteristics": ["elastic waistband", "side pockets", "soft stretch fabric"],
                "occasion": "Lounge & Comfort",
                "search_query": f"women wide leg flowy {dom_color.lower()} lounge pants",
            }
        elif any(w in h_lower for w in ["dress", "gown", "frock", "jumpsuit", "romper", "skirt"]):
            return {
                "category": "Dresses & Jumpsuits",
                "item_type": "dress",
                "department": "Women",
                "dominant_colors": [dom_color],
                "dominant_color": dom_color,
                "pattern": "Floral" if "floral" in h_lower else "Solid",
                "style": f"{dom_color} flowy A-line dress",
                "clothing_characteristics": ["sleeveless", "flowy hemline", "soft cotton blend"],
                "occasion": "Party & Formal",
                "search_query": f"women {dom_color.lower()} floral party dress",
            }
        else:
            # Default running shoes / sneakers matching image color
            return {
                "category": "Shoes & Footwear",
                "item_type": "sneakers",
                "department": "Unisex",
                "dominant_colors": [dom_color],
                "dominant_color": dom_color,
                "pattern": "Solid",
                "style": f"{dom_color} athletic running shoes with cushioned footbed",
                "clothing_characteristics": ["breathable mesh upper", "durable rubber traction sole", "lace-up closure"],
                "occasion": "Athletic & Gym",
                "search_query": f"{dom_color.lower()} athletic running shoes sneakers",
            }
