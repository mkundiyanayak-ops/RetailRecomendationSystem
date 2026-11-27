"""Review items and synthesized review intelligence schemas."""
from typing import List, Optional
from pydantic import BaseModel, Field


class ReviewItem(BaseModel):
    """Single raw customer review."""
    review_id: str = Field(..., description="Unique review ID")
    product_id: str = Field(..., description="Target product ASIN")
    rating: float = Field(..., description="Star rating (1.0 to 5.0)")
    title: str = Field(default="", description="Review headline")
    text: str = Field(..., description="Review body text")
    username: Optional[str] = Field(default=None)
    helpful_votes: int = Field(default=0)
    verified_purchase: bool = Field(default=True)


class ReviewSummary(BaseModel):
    """Grounded synthesis of customer reviews for a candidate product."""
    product_id: str = Field(..., description="Product ASIN")
    total_reviews_analyzed: int = Field(default=0)
    average_sentiment_score: float = Field(default=0.0, description="Sentiment score (0.0 to 1.0)")
    pros: List[str] = Field(default_factory=list, description="Validated positive highlights from reviews")
    cons: List[str] = Field(default_factory=list, description="Validated critical concerns or trade-offs")
    fit_and_comfort: str = Field(default="", description="Insights on sizing, fit true-to-size, comfort")
    durability_notes: str = Field(default="", description="Fabric quality, wash wear, durability notes")
