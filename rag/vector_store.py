"""ChromaDB persistent vector store manager for products and customer reviews."""
import json
import os
from typing import Any, Dict, List, Optional
import chromadb
from config import settings
from observability.logger import get_logger
from observability.metrics import CATALOG_PRODUCTS_TOTAL, CATALOG_REVIEWS_TOTAL
from rag.embeddings import LocalEmbedder
from schemas.product import ProductSpec
from schemas.review import ReviewItem

logger = get_logger("vector_store")


class ChromaVectorStore:
    """Manages persistent ChromaDB collections for product metadata and reviews."""

    def __init__(self, persist_dir: Optional[str] = None):
        self.persist_dir = persist_dir or settings.chroma_persist_dir
        os.makedirs(self.persist_dir, exist_ok=True)
        try:
            self.client = chromadb.PersistentClient(path=self.persist_dir)
            self.embedder = LocalEmbedder()
            self.products_col = self.client.get_or_create_collection(
                name="products",
                metadata={"description": "Retail product spec sheets and descriptions"},
            )
            self.reviews_col = self.client.get_or_create_collection(
                name="reviews",
                metadata={"description": "Customer reviews corpus"},
            )
        except BaseException as e:
            logger.warning(f"Persistent Chroma client failed to initialize ({e}). Initializing clean vector store.")
            fallback_dir = os.path.join(os.path.dirname(self.persist_dir), "chroma_db_v2")
            os.makedirs(fallback_dir, exist_ok=True)
            self.persist_dir = fallback_dir
            self.client = chromadb.PersistentClient(path=self.persist_dir)
            self.embedder = LocalEmbedder()
            self.products_col = self.client.get_or_create_collection(
                name="products",
                metadata={"description": "Retail product spec sheets and descriptions"},
            )
            self.reviews_col = self.client.get_or_create_collection(
                name="reviews",
                metadata={"description": "Customer reviews corpus"},
            )
        self._update_catalog_metrics()

    def _update_catalog_metrics(self):
        try:
            CATALOG_PRODUCTS_TOTAL.set(self.products_col.count())
            CATALOG_REVIEWS_TOTAL.set(self.reviews_col.count())
        except Exception:
            pass

    def add_products(self, products: List[ProductSpec]):
        """Adds or updates products in the vector store."""
        if not products:
            return

        documents = []
        metadatas = []
        ids = []

        for p in products:
            doc_parts = [
                f"Product: {p.name}",
                f"Brand: {p.brand}",
                f"Category: {p.category}",
                f"Price: ₹{p.price_inr:.2f}",
                f"Rating: {p.rating} ({p.reviews_count} reviews)",
                f"Description: {p.description}",
            ]
            if p.specs:
                specs_str = ", ".join([f"{k}: {v}" for k, v in p.specs.items()])
                doc_parts.append(f"Specifications: {specs_str}")

            documents.append(" | ".join(doc_parts))
            ids.append(p.product_id)

            metadata_dict: Dict[str, Any] = {
                "product_id": p.product_id,
                "name": p.name,
                "brand": p.brand,
                "category": p.category,
                "price_inr": float(p.price_inr),
                "rating": float(p.rating),
                "reviews_count": int(p.reviews_count),
                "specs_json": json.dumps(p.specs),
                "description": p.description,
            }
            if p.product_url:
                metadata_dict["product_url"] = p.product_url
            if p.image_url:
                metadata_dict["image_url"] = p.image_url

            metadatas.append(metadata_dict)

        embeddings = self.embedder.embed_texts(documents)
        self.products_col.upsert(
            ids=ids,
            embeddings=embeddings,
            documents=documents,
            metadatas=metadatas,
        )
        self._update_catalog_metrics()
        logger.info(f"Upserted {len(products)} products into ChromaDB.")

    def add_reviews(self, reviews: List[ReviewItem]):
        """Adds customer reviews to the vector store."""
        if not reviews:
            return

        documents = [f"Title: {r.title} | Rating: {r.rating}★ | Review: {r.text}" for r in reviews]
        ids = [r.review_id for r in reviews]
        metadatas = [
            {
                "review_id": r.review_id,
                "product_id": r.product_id,
                "rating": float(r.rating),
                "title": r.title,
                "helpful_votes": int(r.helpful_votes),
                "verified_purchase": bool(r.verified_purchase),
            }
            for r in reviews
        ]

        embeddings = self.embedder.embed_texts(documents)
        self.reviews_col.upsert(
            ids=ids,
            embeddings=embeddings,
            documents=documents,
            metadatas=metadatas,
        )
        self._update_catalog_metrics()

    def query_products(
        self,
        query: str,
        n_results: int = 5,
        where_filter: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """Performs vector similarity search on products."""
        if self.products_col.count() == 0:
            return []

        query_emb = self.embedder.embed_query(query)
        kwargs: Dict[str, Any] = {
            "query_embeddings": [query_emb],
            "n_results": min(n_results, self.products_col.count()),
        }
        if where_filter:
            kwargs["where"] = where_filter

        try:
            results = self.products_col.query(**kwargs)
        except Exception as e:
            logger.warning(f"Vector search with filter failed, falling back to unfiltered: {e}")
            kwargs.pop("where", None)
            results = self.products_col.query(**kwargs)

        items = []
        if results and results.get("ids") and results["ids"][0]:
            for i, pid in enumerate(results["ids"][0]):
                meta = results["metadatas"][0][i] if results.get("metadatas") else {}
                doc = results["documents"][0][i] if results.get("documents") else ""
                dist = results["distances"][0][i] if results.get("distances") else 0.0
                similarity = max(0.0, 1.0 - (dist / 2.0))
                items.append({
                    "product_id": pid,
                    "metadata": meta,
                    "document": doc,
                    "similarity": similarity,
                })

        return items

    def query_reviews_by_product(
        self,
        product_id: str,
        query: Optional[str] = None,
        n_results: int = 5,
    ) -> List[Dict[str, Any]]:
        """Retrieves reviews for a specific product ASIN."""
        if self.reviews_col.count() == 0:
            return []

        if query:
            query_emb = self.embedder.embed_query(query)
            results = self.reviews_col.query(
                query_embeddings=[query_emb],
                n_results=min(n_results, self.reviews_col.count()),
                where={"product_id": product_id},
            )
        else:
            results = self.reviews_col.get(
                where={"product_id": product_id},
                limit=n_results,
            )

        items = []
        if results and results.get("ids"):
            id_list = results["ids"][0] if isinstance(results["ids"][0], list) else results["ids"]
            meta_list = results["metadatas"][0] if isinstance(results["metadatas"][0], list) else results.get("metadatas", [])
            doc_list = results["documents"][0] if isinstance(results.get("documents", [[]])[0], list) else results.get("documents", [])

            for i, rid in enumerate(id_list):
                meta = meta_list[i] if i < len(meta_list) else {}
                doc = doc_list[i] if i < len(doc_list) else ""
                items.append({"review_id": rid, "metadata": meta, "document": doc})

        return items

    def count_products(self) -> int:
        return self.products_col.count()

    def count_reviews(self) -> int:
        return self.reviews_col.count()
