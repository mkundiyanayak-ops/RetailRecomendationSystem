"""OpenAI API client wrapper supporting JSON Mode and function calls."""
import json
import os
from typing import Any, Dict, Optional
from config import settings
from llm.base import BaseLLMClient
from observability.logger import get_logger

logger = get_logger("openai_client")


class OpenAIClient(BaseLLMClient):
    """Client for OpenAI GPT-4o / GPT-4o-mini."""

    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None):
        self.api_key = api_key or settings.openai_api_key or os.getenv("OPENAI_API_KEY")
        self.model = model or settings.openai_model
        try:
            from openai import OpenAI
            self.client = OpenAI(api_key=self.api_key)
        except Exception as e:
            logger.warning(f"Failed to initialize OpenAI SDK: {e}")
            self.client = None

    def generate(
        self,
        prompt: str,
        system_instruction: Optional[str] = None,
        temperature: float = 0.2,
        max_tokens: int = 1024,
    ) -> str:
        if not self.client:
            raise RuntimeError("OpenAI client not initialized. Check OPENAI_API_KEY.")

        messages = []
        if system_instruction:
            messages.append({"role": "system", "content": system_instruction})
        messages.append({"role": "user", "content": prompt})

        resp = self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
        )
        return resp.choices[0].message.content or ""

    def generate_json(
        self,
        prompt: str,
        system_instruction: Optional[str] = None,
        schema: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        if not self.client:
            raise RuntimeError("OpenAI client not initialized.")

        messages = []
        sys_prompt = system_instruction or "You are a helpful assistant. Output valid JSON only."
        messages.append({"role": "system", "content": sys_prompt})
        messages.append({"role": "user", "content": prompt})

        resp = self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            response_format={"type": "json_object"},
            temperature=0.1,
        )
        content = resp.choices[0].message.content or "{}"
        return json.loads(content)

    def supports_vision(self) -> bool:
        return bool(self.client and any(v in str(self.model).lower() for v in ["4o", "vision", "4-turbo", "gpt-4"]))

    def analyze_image(
        self,
        prompt: str,
        image_bytes: Optional[bytes] = None,
        image_base64: Optional[str] = None,
        mime_type: str = "image/jpeg",
    ) -> Dict[str, Any]:
        if not self.client:
            raise RuntimeError("OpenAI client not initialized. Check OPENAI_API_KEY.")

        import base64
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

        data_url = f"data:{mime_type};base64,{b64_str}"
        messages = [
            {"role": "system", "content": "You are an expert fashion AI image analyzer. Output valid JSON only."},
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {"type": "image_url", "image_url": {"url": data_url}},
                ],
            },
        ]
        resp = self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            response_format={"type": "json_object"},
            temperature=0.1,
        )
        content = resp.choices[0].message.content or "{}"
        return json.loads(content)
