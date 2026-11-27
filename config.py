"""Configuration settings for the 5-Agent Retail Recommendation Backend."""
import os
from typing import Literal, Optional
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # LLM Settings
    llm_provider: Literal["mock", "ollama", "openai", "gemini", "google"] = "mock"
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3:latest"
    openai_api_key: Optional[str] = None
    openai_model: str = "gpt-4o"
    gemini_api_key: Optional[str] = None
    gemini_model: str = "gemini-flash-lite-latest"

    # Vector DB / Chroma Settings
    chroma_persist_dir: str = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "chroma_db")
    embedding_model_name: str = "sentence-transformers/all-MiniLM-L6-v2"
    top_k_candidates: int = 5
    top_k_reviews_per_candidate: int = 5

    # Multimodal / Vision Settings
    max_image_upload_size_bytes: int = 10 * 1024 * 1024  # 10 MB limit
    vision_model: str = "gemini-flash-latest"

    # Observability & Server Settings
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    metrics_port: int = 8001
    log_level: str = "INFO"
    enable_metrics_server: bool = False

    # Dataset Paths
    seed_data_dir: str = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
    fashion_products_path: str = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "meta_Amazon_Fashion.jsonl")
    fashion_reviews_path: str = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "Amazon_Fashion.jsonl")

    # Database Settings
    database_url: str = "sqlite:///./retail_recommendations.db"

    # Authentication & JWT Settings
    jwt_secret_key: str = "retail-xai-super-secret-key-change-in-prod-2026"
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 1440  # 24 hours

    model_config = SettingsConfigDict(env_prefix="AGENTIC_", env_file=".env", extra="ignore")


settings = Settings()
