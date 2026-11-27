"""Pydantic schemas for User Queries and Recommendation History endpoints."""
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class UserQueryCreate(BaseModel):
    query: str = Field(..., min_length=1, description="Original natural language shopping query")
    budget: Optional[float] = None
    product_category: Optional[str] = None
    preferred_brand: Optional[str] = None
    intended_usage: Optional[str] = None
    other_preferences: Optional[Dict[str, Any]] = None


class UserQueryResponse(BaseModel):
    id: str
    user_id: str
    original_query: str
    budget: Optional[float] = None
    product_category: Optional[str] = None
    preferred_brand: Optional[str] = None
    intended_usage: Optional[str] = None
    other_preferences: Optional[Dict[str, Any]] = None
    created_at: Optional[str] = None
    has_recommendation: bool = False
    recommendation_id: Optional[str] = None


class RecommendationHistoryResponse(BaseModel):
    id: str
    user_id: str
    query_id: Optional[str] = None
    original_query: Optional[str] = None
    recommended_product_details: Dict[str, Any]
    product_price: float
    product_attributes: Dict[str, Any]
    recommendation_explanation: str
    recommendation_status: str
    created_at: Optional[str] = None


class AgentStatusItem(BaseModel):
    id: str
    agent_name: str
    execution_status: str
    start_time: Optional[str] = None
    completion_time: Optional[str] = None
    error_info: Optional[str] = None
    created_at: Optional[str] = None


class AgentStatusResponse(BaseModel):
    query_id: str
    statuses: List[AgentStatusItem]
