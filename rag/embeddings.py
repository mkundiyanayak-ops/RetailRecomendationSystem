"""Embeddings extractor using local SentenceTransformers or fast fallback hashing."""
import hashlib
import numpy as np
from typing import List
from config import settings
from observability.logger import get_logger

logger = get_logger("embeddings")


class LocalEmbedder:
    """Extracts dense vector representations for product and review text."""

    def __init__(self, model_name: str = settings.embedding_model_name):
        self.model_name = model_name
        self.model = None
        self._dim = 384
        try:
            import os
            os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"
            os.environ["TRANSFORMERS_NO_ADVISORY_WARNINGS"] = "1"
            from sentence_transformers import SentenceTransformer
            try:
                self.model = SentenceTransformer(self.model_name, local_files_only=True)
            except Exception:
                self.model = None

            if self.model is not None:
                if hasattr(self.model, "get_embedding_dimension"):
                    self._dim = self.model.get_embedding_dimension()
                else:
                    self._dim = self.model.get_sentence_embedding_dimension()
        except Exception as e:
            logger.info(f"Using lightweight deterministic hash embedder: {e}")

    def embed_texts(self, texts: List[str]) -> List[List[float]]:
        """Embeds a list of strings into dense float vectors."""
        if not texts:
            return []

        if self.model is not None:
            embeddings = self.model.encode(texts, convert_to_numpy=True, normalize_embeddings=True)
            return embeddings.tolist()

        # Deterministic lightweight hash fallback
        results = []
        for text in texts:
            vec = np.zeros(self._dim, dtype=np.float32)
            words = text.lower().split()
            for w in words:
                h = int(hashlib.md5(w.encode("utf-8")).hexdigest(), 16)
                idx = h % self._dim
                vec[idx] += 1.0
            norm = np.linalg.norm(vec)
            if norm > 0:
                vec = vec / norm
            results.append(vec.tolist())

        return results

    def embed_query(self, query: str) -> List[float]:
        """Embeds a single query string."""
        return self.embed_texts([query])[0]
