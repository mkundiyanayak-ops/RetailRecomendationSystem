"""Abstract base interface for LLM client providers."""
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional


class BaseLLMClient(ABC):
    """Abstract interface for LLM clients supporting text completions and structured JSON."""

    @abstractmethod
    def generate(
        self,
        prompt: str,
        system_instruction: Optional[str] = None,
        temperature: float = 0.2,
        max_tokens: int = 1024,
    ) -> str:
        """Generates raw text completion from the LLM."""
        pass

    @abstractmethod
    def generate_json(
        self,
        prompt: str,
        system_instruction: Optional[str] = None,
        schema: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Generates and parses structured JSON output from the LLM."""
        pass

    def supports_vision(self) -> bool:
        """Indicates whether this client supports visual image analysis."""
        return False

    def analyze_image(
        self,
        prompt: str,
        image_bytes: Optional[bytes] = None,
        image_base64: Optional[str] = None,
        mime_type: str = "image/jpeg",
    ) -> Dict[str, Any]:
        """Analyzes an image and returns structured fashion attributes."""
        raise NotImplementedError("This LLM provider does not support vision.")
