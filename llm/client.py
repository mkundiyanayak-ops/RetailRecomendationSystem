"""LLM Client factory function."""
from typing import Optional
from config import settings
from llm.base import BaseLLMClient
from llm.gemini_client import GeminiClient
from llm.mock_client import MockLLMClient
from llm.ollama_client import OllamaClient
from llm.openai_client import OpenAIClient
from observability.logger import get_logger

logger = get_logger("llm_factory")


def get_llm_client(provider: Optional[str] = None) -> BaseLLMClient:
    """Returns the configured LLM client instance."""
    prov = (provider or settings.llm_provider).lower()
    if prov in ["openai", "gpt"]:
        return OpenAIClient()
    elif prov in ["gemini", "google"]:
        return GeminiClient()
    elif prov in ["ollama", "local"]:
        return OllamaClient()
    else:
        return MockLLMClient()
