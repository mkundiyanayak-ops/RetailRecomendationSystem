import base64
import json
import os
import re
from typing import Any, Dict, Optional
import requests
from config import settings
from llm.base import BaseLLMClient
from observability.logger import get_logger

logger = get_logger("gemini_client")


class GeminiClient(BaseLLMClient):
    """Client for Google Gemini (e.g. gemini-3.8-flash)."""

    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None):
        self.api_key = (
            api_key
            or settings.gemini_api_key
            or os.getenv("GEMINI_API_KEY")
            or os.getenv("AGENTIC_GEMINI_API_KEY")
        )
        self.model_name = model or settings.gemini_model or "gemini-3.8-flash"
        self.client = None
        self._sdk_type = None

        # Try official google.genai SDK first
        try:
            from google import genai
            self.client = genai.Client(api_key=self.api_key)
            self._sdk_type = "genai"
            logger.info(f"Initialized Google GenAI client with model: {self.model_name}")
        except Exception as e:
            logger.info(f"google.genai SDK not used, trying legacy google.generativeai: {e}")
            try:
                import google.generativeai as legacy_genai
                if self.api_key:
                    legacy_genai.configure(api_key=self.api_key)
                self.client = legacy_genai.GenerativeModel(model_name=self.model_name)
                self._sdk_type = "legacy"
            except Exception as ex:
                logger.warning(f"Could not configure Google Generative AI SDK: {ex}")
                self.client = None

    def generate(
        self,
        prompt: str,
        system_instruction: Optional[str] = None,
        temperature: float = 0.2,
        max_tokens: int = 1024,
    ) -> str:
        if not self.client:
            logger.warning("Gemini client not initialized. Falling back to Mock LLM client.")
            from llm.mock_client import MockLLMClient
            return MockLLMClient().generate(prompt, system_instruction, temperature, max_tokens)

        full_prompt = f"{system_instruction}\n\n{prompt}" if system_instruction else prompt

        if self._sdk_type == "genai":
            candidate_models = [self.model_name]
            for fallback in ["gemini-flash-lite-latest", "gemini-3.1-flash-lite", "gemini-3.8-flash"]:
                if fallback not in candidate_models:
                    candidate_models.append(fallback)

            last_error = None
            for model_to_try in candidate_models:
                try:
                    response = self.client.models.generate_content(
                        model=model_to_try,
                        contents=full_prompt,
                    )
                    return response.text or ""
                except Exception as e:
                    last_error = e
                    logger.warning(f"Gemini generation with {model_to_try} failed: {e}. Trying fallback if available.")
            logger.warning(f"All Gemini models failed ({last_error}). Falling back to Mock LLM client.")
            from llm.mock_client import MockLLMClient
            return MockLLMClient().generate(prompt, system_instruction, temperature, max_tokens)
        else:
            try:
                response = self.client.generate_content(full_prompt)
                return response.text or ""
            except Exception as e:
                logger.warning(f"Gemini legacy generation failed: {e}. Falling back to Mock LLM client.")
                from llm.mock_client import MockLLMClient
                return MockLLMClient().generate(prompt, system_instruction, temperature, max_tokens)

    def generate_json(
        self,
        prompt: str,
        system_instruction: Optional[str] = None,
        schema: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        if not self.client:
            logger.warning("Gemini client not initialized. Falling back to Mock LLM client for JSON.")
            from llm.mock_client import MockLLMClient
            return MockLLMClient().generate_json(prompt, system_instruction, schema)

        json_prompt = (
            f"{system_instruction or 'Extract and output valid JSON only.'}\n\n"
            f"{prompt}\n\n"
            f"IMPORTANT: Respond with ONLY a valid JSON object. Do not include extra markdown outside the JSON."
        )

        try:
            raw_text = self.generate(json_prompt)
            text = raw_text.strip()

            # Clean markdown wrappers if present
            text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.MULTILINE)
            text = re.sub(r"```$", "", text, flags=re.MULTILINE)
            text = text.strip()

            # Find first { and last }
            start_idx = text.find("{")
            end_idx = text.rfind("}")
            if start_idx != -1 and end_idx != -1 and end_idx > start_idx:
                text = text[start_idx : end_idx + 1]

            return json.loads(text)
        except Exception as e:
            logger.warning(f"Gemini JSON generation/decoding failed: {e}. Falling back to Mock LLM client.")
            from llm.mock_client import MockLLMClient
            return MockLLMClient().generate_json(prompt, system_instruction, schema)

    def supports_vision(self) -> bool:
        return bool(self.api_key)

    def analyze_image(
        self,
        prompt: str,
        image_bytes: Optional[bytes] = None,
        image_base64: Optional[str] = None,
        mime_type: str = "image/jpeg",
    ) -> Dict[str, Any]:
        if not self.api_key:
            raise RuntimeError(
                "Gemini vision requires an API key. Please configure GEMINI_API_KEY in .env or settings."
            )

        # Prepare pure base64 string
        if image_bytes:
            b64_str = base64.b64encode(image_bytes).decode("utf-8")
        elif image_base64:
            if "," in image_base64:
                header, b64_str = image_base64.split(",", 1)
                if "image/png" in header:
                    mime_type = "image/png"
                elif "image/webp" in header:
                    mime_type = "image/webp"
                elif "image/jpeg" in header or "image/jpg" in header:
                    mime_type = "image/jpeg"
            else:
                b64_str = image_base64
        else:
            raise ValueError("Either image_bytes or image_base64 must be provided.")

        candidate_models = [settings.vision_model, "gemini-flash-latest", "gemini-3.8-flash", "gemini-flash-lite-latest"]
        seen = set()
        models_to_try = [m for m in candidate_models if m and not (m in seen or seen.add(m))]

        last_error = None
        for model in models_to_try:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={self.api_key}"
            payload = {
                "contents": [{
                    "parts": [
                        {"text": prompt},
                        {"inlineData": {"mimeType": mime_type, "data": b64_str}}
                    ]
                }],
                "generationConfig": {"responseMimeType": "application/json"}
            }
            try:
                resp = requests.post(url, json=payload, timeout=25)
                if resp.status_code == 200:
                    data = resp.json()
                    candidates = data.get("candidates", [])
                    if candidates and "content" in candidates[0]:
                        parts = candidates[0]["content"].get("parts", [])
                        if parts and "text" in parts[0]:
                            text = parts[0]["text"].strip()
                            # Clean markdown code blocks if any
                            text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.MULTILINE)
                            text = re.sub(r"```$", "", text, flags=re.MULTILINE).strip()
                            s_idx = text.find("{")
                            e_idx = text.rfind("}")
                            if s_idx != -1 and e_idx != -1:
                                text = text[s_idx : e_idx + 1]
                            return json.loads(text)
                else:
                    last_error = f"HTTP {resp.status_code}: {resp.text}"
                    logger.warning(f"Gemini vision call to {model} returned: {last_error}")
            except Exception as e:
                last_error = str(e)
                logger.warning(f"Gemini vision call to {model} failed: {e}")

        logger.warning(f"All Gemini vision model attempts failed ({last_error}). Gracefully falling back to deterministic Mock LLM vision client.")
        from llm.mock_client import MockLLMClient
        return MockLLMClient().analyze_image(
            prompt=prompt,
            image_bytes=image_bytes,
            image_base64=image_base64,
            mime_type=mime_type,
        )

