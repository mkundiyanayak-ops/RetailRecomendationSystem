"""Explainable AI (XAI) recommendation and comparison schemas."""
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field
from schemas.product import ProductSpec


class EvidenceItem(BaseModel):
    """Verifiable evidence citation for an explainable recommendation claim."""
    criterion: str = Field(..., description="Target requirement (e.g., 'Budget Match', 'Occasion Match')")
    claimed_value: str = Field(..., description="Claim made about the product")
    source_chunk_or_spec: str = Field(..., description="Verifiable ground-truth citation from metadata or review corpus")
    verified: bool = Field(default=True, description="Whether claim is verified against catalog ground-truth")


class ComparisonItem(BaseModel):
    """Side-by-side comparison between the top recommendation and an alternative."""
    product_id: str = Field(..., description="Alternative ASIN")
    product_name: str = Field(..., description="Alternative product title")
    brand: str = Field(..., description="Alternative brand")
    price_inr: float = Field(..., description="Alternative price in INR")
    rating: float = Field(..., description="Alternative average star rating")
    image_url: Optional[str] = Field(default=None, description="Product image link")
    product_url: Optional[str] = Field(default=None, description="Verifiable Amazon product detail URL")
    key_differentiators: List[str] = Field(default_factory=list, description="Distinguishing features / specs")
    relative_tradeoff: str = Field(default="", description="Why choose top pick over this alternative")
    category: Optional[str] = Field(default="Apparel & Fashion", description="Product category")
    department: Optional[str] = Field(default="Unisex", description="Target department")
    reviews_count: Optional[int] = Field(default=0, description="Number of customer reviews")
    specs: Optional[Dict[str, Any]] = Field(default_factory=dict, description="Detailed product catalog specifications")


class CitationItem(BaseModel):
    """Verifiable catalog, media, and review ground-truth citation."""
    source_type: str = Field(..., description="E.g., 'Product Catalog', 'Customer Review', 'Image Media'")
    product_id: str = Field(..., description="ASIN or identifier")
    title: str = Field(..., description="Item or review title")
    url: Optional[str] = Field(default=None, description="Direct URL or image link for verification")
    verification_snippet: str = Field(..., description="Exact field snippet used to verify claim")


class RecommendationOutput(BaseModel):
    """Complete Explainable AI recommendation response."""
    top_recommendation: Optional[ProductSpec] = Field(default=None, description="Top recommended product")
    price_inr: float = Field(default=0.0, description="Price in INR")
    currency: str = Field(default="INR", description="Catalog display currency")
    budget_display: Optional[str] = Field(default=None, description="Formatted budget string")
    why_selected: List[EvidenceItem] = Field(default_factory=list, description="Grounded checklist of selection rationale")
    comparisons: List[ComparisonItem] = Field(default_factory=list, description="Structured alternatives comparison")
    citations: List[CitationItem] = Field(default_factory=list, description="Verifiable ground-truth citations")
    final_verdict: str = Field(..., description="Transparent, hallucination-free final recommendation summary")
    trace_id: str = Field(..., description="Unique observability trace ID")
    execution_time_ms: float = Field(default=0.0, description="End-to-end pipeline execution latency in ms")
    agent_latencies: Dict[str, float] = Field(default_factory=dict, description="Latency breakdown per agent")
    route_type: str = Field(default="full_path", description="Router decision: 'fast_path' (1 agent) or 'full_path' (5 agents)")
    router_reason: str = Field(default="", description="Cascading router classification explanation")
    executed_agents: List[str] = Field(default_factory=list, description="List of agents actually executed for this query")
    dept_adapted_notice: Optional[str] = Field(default=None, description="Notice if user query department was adapted or item was unavailable in requested department")
    is_available: bool = Field(default=True, description="Whether matching products exist in the catalog")
    no_results_reason: Optional[str] = Field(default=None, description="category_unavailable, product_not_found, budget_mismatch, attribute_mismatch, technical_error")
    no_results_message: Optional[str] = Field(default=None, description="Clear explanatory message when no products match")
    original_query: Optional[str] = Field(default=None, description="The original user query")
    suggested_categories: List[str] = Field(default_factory=list, description="Available catalog categories to suggest to the user")

