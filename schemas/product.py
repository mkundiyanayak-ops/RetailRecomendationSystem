"""Product specifications and candidate schema representations."""
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class ProductSpec(BaseModel):
    """Complete product metadata specification."""
    product_id: str = Field(..., description="Unique product ASIN or ID")
    name: str = Field(..., description="Product title / name")
    brand: str = Field(default="Amazon Fashion", description="Brand name")
    category: str = Field(default="Apparel & Fashion", description="Standardized product category")
    price_inr: float = Field(..., description="Product price")
    list_price_inr: Optional[float] = Field(default=None, description="Original list price before discount")
    rating: float = Field(default=0.0, description="Average customer rating (0-5 stars)")
    reviews_count: int = Field(default=0, description="Total number of customer ratings / reviews")
    description: str = Field(default="", description="Full product description and feature highlights")
    specs: Dict[str, Any] = Field(default_factory=dict, description="Detailed attributes (material, department, closure, origin)")
    is_best_seller: bool = Field(default=False, description="Whether product is marked as a best seller")
    bought_last_month: int = Field(default=0, description="Estimated units bought in last month")
    image_url: Optional[str] = Field(default=None, description="High-resolution image URL")
    product_url: Optional[str] = Field(default=None, description="Amazon product detail page URL")


class ProductCandidate(BaseModel):
    """Scored product candidate retrieved for the user request."""
    product: ProductSpec
    retrieval_score: float = Field(default=0.0, description="Relevance similarity score (0.0 to 1.0)")
    spec_match_score: float = Field(default=1.0, description="Constraint adherence score (0.0 to 1.0)")
    matched_criteria: List[str] = Field(default_factory=list, description="Criteria successfully satisfied")
    unmatched_criteria: List[str] = Field(default_factory=list, description="Criteria not met or trade-offs")
