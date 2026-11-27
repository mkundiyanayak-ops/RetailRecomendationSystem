"""Multimodal fashion image analyzer and visual attribute extractor."""
import base64
import io
import os
import re
from typing import Any, Dict, List, Optional, Tuple
from PIL import Image
from config import settings
from llm.base import BaseLLMClient
from llm.client import get_llm_client
from observability.logger import get_logger

logger = get_logger("image_analyzer")

# Supported image MIME types and formats
SUPPORTED_FORMATS = {"JPEG": "image/jpeg", "PNG": "image/png", "WEBP": "image/webp"}


class VisionConfigurationError(RuntimeError):
    """Raised when visual search is requested but no vision-capable model is configured."""
    pass


class InvalidImageError(ValueError):
    """Raised when an uploaded file is not a valid or supported image."""
    pass


def validate_image_bytes(
    image_bytes: bytes,
    max_size_bytes: int = settings.max_image_upload_size_bytes,
) -> Tuple[bool, str, str]:
    """Validates image byte size, format, and internal data integrity.
    
    Returns:
        (is_valid, mime_type, error_message)
    """
    if not image_bytes:
        return False, "", "Image payload is empty (0 bytes)."

    if len(image_bytes) > max_size_bytes:
        max_mb = max_size_bytes / (1024 * 1024)
        actual_mb = len(image_bytes) / (1024 * 1024)
        return False, "", f"Image size ({actual_mb:.2f} MB) exceeds maximum allowed limit ({max_mb:.0f} MB)."

    try:
        # Step 1: verify internal integrity (detects corrupt/truncated files)
        with Image.open(io.BytesIO(image_bytes)) as img:
            img.verify()

        # Step 2: re-open to inspect format (verify() closes/invalidates the image)
        with Image.open(io.BytesIO(image_bytes)) as img:
            fmt = (img.format or "").upper()
            if fmt == "JPG":
                fmt = "JPEG"

            if fmt not in SUPPORTED_FORMATS:
                return (
                    False,
                    "",
                    f"Unsupported image format: '{fmt}'. Supported formats: JPEG, JPG, PNG, WebP.",
                )

            mime_type = SUPPORTED_FORMATS[fmt]
            return True, mime_type, ""

    except Exception as e:
        return False, "", f"Corrupted or invalid image data: {str(e)}"


def extract_bytes_and_mime(
    image_path: Optional[str] = None,
    image_base64: Optional[str] = None,
) -> Tuple[bytes, str, str]:
    """Extracts raw bytes, detected MIME type, and source label from path or base64.
    
    Returns:
        (image_bytes, mime_type, source_label)
    """
    if image_path:
        if not os.path.exists(image_path):
            raise FileNotFoundError(f"Image file not found at path: '{image_path}'")
        with open(image_path, "rb") as f:
            b = f.read()
        ext = os.path.splitext(image_path)[1].lower()
        mime = "image/png" if ext == ".png" else "image/webp" if ext == ".webp" else "image/jpeg"
        return b, mime, os.path.basename(image_path)

    if image_base64:
        clean_b64 = image_base64.strip()
        mime = "image/jpeg"
        if clean_b64.startswith("data:"):
            header, _, data_part = clean_b64.partition(",")
            clean_b64 = data_part
            if "image/png" in header:
                mime = "image/png"
            elif "image/webp" in header:
                mime = "image/webp"
            elif "image/jpeg" in header or "image/jpg" in header:
                mime = "image/jpeg"

        try:
            b = base64.b64decode(clean_b64)
            return b, mime, "base64_data"
        except Exception as e:
            raise InvalidImageError(f"Failed to decode base64 image data: {str(e)}")

    raise ValueError("Neither image_path nor image_base64 was provided.")


FASHION_VISION_PROMPT = """You are an expert fashion retail AI stylist and catalog analyst.
Analyze this apparel, clothing, or footwear image in detail and extract structured fashion attributes for catalog retrieval.

Extract and output a valid JSON object with EXACTLY the following keys:
- "category": Standard Amazon Fashion category ("Tops & Shirts", "Pants & Leggings", "Dresses & Jumpsuits", "Socks & Hosiery", "Shoes & Footwear", "Outerwear & Jackets", "Jewelry & Watches", "Bags & Luggage", "Swimwear", "Underwear & Sleepwear", "Apparel & Fashion").
- "item_type": Specific garment / footwear item name (e.g. "sneakers", "running shoes", "t-shirt", "dress", "hoodie", "jeans", "sandals", "boots", "socks", "palazzo", "jacket").
- "department": Target department ("Men", "Women", "Unisex", or "Kids").
- "dominant_colors": Array of visible dominant colors (e.g. ["Black", "White"]).
- "dominant_color": Primary dominant color (e.g. "Black").
- "pattern": Pattern description ("Solid", "Striped", "Floral", "Graphic", "Plaid", "Camouflage", etc.).
- "style": Style, cut, or silhouette description (e.g. "Athletic low-top running shoes with cushioned sole", "Casual slim fit crewneck", "Flowy wide leg").
- "clothing_characteristics": Array of specific visible details (e.g. ["breathable mesh upper", "cushioned rubber sole", "lace-up closure"]).
- "occasion": Likely occasion / purpose ("Athletic & Gym", "Casual Daily Wear", "Party & Formal", "Lounge & Comfort", "Work & Office").
- "visual_search_query": Concise search query representing this item for catalog product retrieval (e.g. "black athletic running sneakers").

Output valid JSON only. Do not include markdown codeblocks or extra text outside JSON."""


class ImageAnalyzer:
    """Extracts structured fashion attributes using a configured vision-capable LLM."""

    def __init__(self, llm_client: Optional[BaseLLMClient] = None):
        self.llm = llm_client

    def _resolve_vision_client(self) -> BaseLLMClient:
        """Finds or initializes a vision-capable LLM client."""
        # 1. Use explicitly supplied client if provided
        if self.llm is not None:
            if self.llm.supports_vision():
                return self.llm
            raise VisionConfigurationError(
                f"No vision-capable model provider is configured. Configured LLM client ({self.llm.__class__.__name__}) does not support vision capability."
            )

        # 2. Check default factory client
        active_client = get_llm_client()
        if active_client.supports_vision():
            return active_client

        # 3. Check if Gemini is configured (even if default provider was mock/ollama)
        from llm.gemini_client import GeminiClient
        gemini = GeminiClient()
        if gemini.supports_vision():
            return gemini

        # 4. Check if OpenAI is configured with vision model
        from llm.openai_client import OpenAIClient
        openai = OpenAIClient()
        if openai.supports_vision():
            return openai

        # 5. Check if active client is MockLLMClient and can simulate vision
        from llm.mock_client import MockLLMClient
        if isinstance(active_client, MockLLMClient) and active_client.supports_vision():
            return active_client

        raise VisionConfigurationError(
            "No vision-capable model provider is configured. "
            "Please configure GEMINI_API_KEY in .env (recommended for Gemini 2.5/3.8 Flash Vision) "
            "or OPENAI_API_KEY with GPT-4o to enable image search."
        )

    def analyze(
        self,
        image_bytes: bytes,
        mime_type: str = "image/jpeg",
        filename_hint: str = "",
    ) -> Dict[str, Any]:
        """Analyzes fashion product image and returns structured catalog attributes."""
        vision_client = self._resolve_vision_client()
        logger.info(f"Analyzing fashion image with provider: {vision_client.__class__.__name__}")

        prompt = FASHION_VISION_PROMPT
        if filename_hint and filename_hint != "base64_data":
            prompt += f"\nNote: Image filename hint is '{filename_hint}'."

        raw_attrs = vision_client.analyze_image(
            prompt=prompt,
            image_bytes=image_bytes,
            mime_type=mime_type,
        )

        # Normalize and sanitize extracted attributes
        category = raw_attrs.get("category") or "Apparel & Fashion"
        item_type = raw_attrs.get("item_type") or "clothing"
        dept = raw_attrs.get("department") or "Unisex"
        colors = raw_attrs.get("dominant_colors") or []
        if isinstance(colors, str):
            colors = [colors]
        dom_color = raw_attrs.get("dominant_color") or (colors[0] if colors else "Black")
        pattern = raw_attrs.get("pattern") or "Solid"
        style = raw_attrs.get("style") or f"{dom_color} {pattern} {item_type}".strip()
        chars = raw_attrs.get("clothing_characteristics") or []
        if isinstance(chars, str):
            chars = [chars]
        occasion = raw_attrs.get("occasion") or "Casual Daily Wear"
        search_query = raw_attrs.get("visual_search_query") or f"{dom_color} {pattern} {item_type} {style}".strip()

        return {
            "category": category,
            "visual_category": category,  # Backwards compatibility with previous stub
            "item_type": item_type,
            "department": dept,
            "dominant_colors": colors,
            "dominant_color": dom_color,
            "pattern": pattern,
            "style": style,
            "clothing_characteristics": chars,
            "occasion": occasion,
            "visual_search_query": search_query,
            "image_processed": True,
        }


def parse_image_intent(
    image_path: Optional[str] = None,
    image_base64: Optional[str] = None,
    llm_client: Optional[BaseLLMClient] = None,
    raise_on_config_error: bool = False,
) -> Dict[str, Any]:
    """Extracts structured visual fashion attributes from an uploaded image.
    
    Validates image bytes, enforces the 10 MB limit, and dispatches to a vision model.
    Falls back gracefully if image features cannot be extracted.
    """
    if not image_path and not image_base64:
        return {}

    try:
        image_bytes, detected_mime, source = extract_bytes_and_mime(
            image_path=image_path,
            image_base64=image_base64,
        )

        is_valid, mime_type, err_msg = validate_image_bytes(image_bytes)
        if not is_valid:
            logger.error(f"Image validation failed: {err_msg}")
            raise InvalidImageError(err_msg)

        analyzer = ImageAnalyzer(llm_client=llm_client)
        attributes = analyzer.analyze(
            image_bytes=image_bytes,
            mime_type=mime_type or detected_mime,
            filename_hint=source,
        )
        attributes["source"] = source
        logger.info(
            f"Successfully parsed visual fashion attributes: "
            f"Category='{attributes.get('category')}', Item='{attributes.get('item_type')}', "
            f"Color='{attributes.get('dominant_color')}', Pattern='{attributes.get('pattern')}'"
        )
        return attributes

    except VisionConfigurationError as vce:
        logger.warning(f"Vision configuration error: {vce}")
        if raise_on_config_error:
            raise
        return {
            "error": str(vce),
            "vision_configured": False,
            "image_processed": False,
        }
    except InvalidImageError as iie:
        logger.error(f"Invalid image error: {iie}")
        raise
    except Exception as e:
        logger.error(f"Image intent parsing failed: {e}", exc_info=True)
        if raise_on_config_error:
            raise
        return {
            "error": str(e),
            "image_processed": False,
        }
