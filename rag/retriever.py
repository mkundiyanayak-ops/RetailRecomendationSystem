"""Hybrid retriever combining semantic vector search, catalog metadata, and review corpus."""
import json
from typing import Any, Dict, List, Optional
from models.data_loader import FashionDataLoader
from observability.logger import get_logger
from rag.vector_store import ChromaVectorStore
from schemas.intent import UserIntent
from schemas.product import ProductCandidate, ProductSpec
from schemas.review import ReviewItem

logger = get_logger("retriever")


class HybridRetriever:
    """Combines vector similarity search with structured metadata filtering."""

    def __init__(self, vector_store: Optional[ChromaVectorStore] = None):
        self.vector_store = vector_store or ChromaVectorStore()
        self.data_loader = FashionDataLoader()

    def retrieve_candidates(
        self,
        intent: UserIntent,
        top_k: int = 5,
    ) -> List[ProductCandidate]:
        """Retrieves and scores candidate products matching the user's intent."""
        where_filter: Dict[str, Any] = {}
        if intent.budget_inr:
            where_filter["price_inr"] = {"$lte": float(intent.budget_inr * 1.05)}

        base_query = getattr(intent, "search_query", None) or intent.raw_query
        query_text = f"{base_query} {intent.category} {intent.purpose}"
        if getattr(intent, "image_features", None):
            img_f = intent.image_features
            query_text += f" {img_f.get('dominant_color', '')} {img_f.get('style', '')}"

        vector_results = self.vector_store.query_products(
            query=query_text,
            n_results=top_k * 2,
            where_filter=where_filter if where_filter else None,
        )

        candidates: List[ProductCandidate] = []
        for res in vector_results:
            meta = res["metadata"]
            specs = json.loads(meta.get("specs_json", "{}")) if meta.get("specs_json") else {}

            product = ProductSpec(
                product_id=meta.get("product_id", res["product_id"]),
                name=meta.get("name", "Unknown Product"),
                brand=meta.get("brand", "Generic"),
                category=meta.get("category", intent.category),
                price_inr=float(meta.get("price_inr", 0.0)),
                rating=float(meta.get("rating", 0.0)),
                reviews_count=int(meta.get("reviews_count", 0)),
                description=meta.get("description", res["document"]),
                specs=specs,
                product_url=meta.get("product_url"),
                image_url=meta.get("image_url"),
            )

            # Evaluate constraint criteria
            matched: List[str] = []
            unmatched: List[str] = []

            if intent.budget_inr:
                if product.price_inr <= intent.budget_inr * 1.05:
                    matched.append(f"Budget <= ₹{intent.budget_inr:.2f}")
                else:
                    unmatched.append(f"Price ₹{product.price_inr:.2f} exceeds ₹{intent.budget_inr:.2f}")

            if intent.department and intent.department.lower() != "unisex":
                prod_dept = str(specs.get("department") or meta.get("department", "")).lower()
                if intent.department.lower() in prod_dept:
                    matched.append(f"Department: {intent.department}")

            if getattr(intent, "image_features", None):
                img_f = intent.image_features
                color_choice = intent.spec_requirements.color if intent.spec_requirements and intent.spec_requirements.color else img_f.get("dominant_color")
                if color_choice:
                    matched.append(f"Visual Color: {color_choice}")
                if img_f.get("style"):
                    matched.append(f"Visual Style: {img_f.get('style')}")

            spec_score = max(0.5, 1.0 - (len(unmatched) * 0.25))

            candidates.append(
                ProductCandidate(
                    product=product,
                    retrieval_score=res["similarity"],
                    spec_match_score=spec_score,
                    matched_criteria=matched,
                    unmatched_criteria=unmatched,
                )
            )

        # Sort candidates by combined score
        candidates.sort(key=lambda c: (c.retrieval_score * 0.6 + c.spec_match_score * 0.4), reverse=True)
        return candidates[:top_k]

    def get_reviews_for_product(
        self,
        product_id: str,
        query: Optional[str] = None,
        max_reviews: int = 5,
    ) -> List[ReviewItem]:
        """Fetches reviews from vector store or streams from Amazon Fashion review corpus."""
        reviews_raw = self.vector_store.query_reviews_by_product(
            product_id=product_id,
            query=query,
            n_results=max_reviews,
        )

        reviews: List[ReviewItem] = []
        for r in reviews_raw:
            meta = r.get("metadata", {})
            reviews.append(
                ReviewItem(
                    review_id=r.get("review_id", f"rev_{product_id}"),
                    product_id=product_id,
                    rating=float(meta.get("rating", 5.0)),
                    title=meta.get("title", ""),
                    text=r.get("document", ""),
                    helpful_votes=int(meta.get("helpful_votes", 0)),
                    verified_purchase=bool(meta.get("verified_purchase", True)),
                )
            )

        if not reviews:
            # Fallback to streaming directly from dataset
            streamed = self.data_loader.stream_reviews_for_asin(product_id, max_reviews=max_reviews)
            for item in streamed:
                reviews.append(ReviewItem(**item))

        return reviews
