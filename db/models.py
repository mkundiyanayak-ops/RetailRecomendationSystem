"""SQLAlchemy database models for Users, Queries, Recommendations, and Agent Activities."""
import uuid
from datetime import datetime, timezone
from typing import Any, Dict
from sqlalchemy import (
    Column,
    String,
    Float,
    DateTime,
    ForeignKey,
    Text,
    JSON,
    Index,
)
from sqlalchemy.orm import relationship
from db.database import Base


def generate_uuid() -> str:
    return str(uuid.uuid4())


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    """User account model for authentication and profile management."""
    __tablename__ = "users"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    full_name = Column(String(120), nullable=False)
    email = Column(String(255), unique=True, nullable=False, index=True)
    hashed_password = Column(String(255), nullable=False)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    last_login_at = Column(DateTime(timezone=True), nullable=True)

    # Relationships
    queries = relationship("UserQuery", back_populates="user", cascade="all, delete-orphan", order_by="desc(UserQuery.created_at)")
    recommendations = relationship("RecommendationHistory", back_populates="user", cascade="all, delete-orphan", order_by="desc(RecommendationHistory.created_at)")
    activities = relationship("AgentExecutionHistory", back_populates="user", cascade="all, delete-orphan", order_by="desc(AgentExecutionHistory.created_at)")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "full_name": self.full_name,
            "email": self.email,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "last_login_at": self.last_login_at.isoformat() if self.last_login_at else None,
        }


class UserQuery(Base):
    """Persisted user search queries and parsed constraints."""
    __tablename__ = "user_queries"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    original_query = Column(Text, nullable=False)
    budget = Column(Float, nullable=True)
    product_category = Column(String(100), nullable=True)
    preferred_brand = Column(String(100), nullable=True)
    intended_usage = Column(String(150), nullable=True)
    other_preferences = Column(JSON, nullable=True)  # spec_requirements, department, color, etc.
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False, index=True)

    # Relationships
    user = relationship("User", back_populates="queries")
    recommendations = relationship("RecommendationHistory", back_populates="query", cascade="all, delete-orphan")
    agent_executions = relationship("AgentExecutionHistory", back_populates="query", cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_user_queries_user_created", "user_id", "created_at"),
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "original_query": self.original_query,
            "budget": self.budget,
            "product_category": self.product_category,
            "preferred_brand": self.preferred_brand,
            "intended_usage": self.intended_usage,
            "other_preferences": self.other_preferences or {},
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class RecommendationHistory(Base):
    """Persisted recommendation outcomes, grounded explanations, and alternatives."""
    __tablename__ = "recommendation_history"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    query_id = Column(String(36), ForeignKey("user_queries.id", ondelete="SET NULL"), nullable=True, index=True)
    recommended_product_details = Column(JSON, nullable=False)  # ProductSpec dict, ASIN, title, etc.
    product_price = Column(Float, nullable=False)
    product_attributes = Column(JSON, nullable=True)  # confirmed vs unverified specs, brand, department
    recommendation_explanation = Column(Text, nullable=False)  # Grounded verdict & why_selected
    recommendation_status = Column(String(50), default="completed", nullable=False)  # completed, partial, failed
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False, index=True)

    # Relationships
    user = relationship("User", back_populates="recommendations")
    query = relationship("UserQuery", back_populates="recommendations")

    __table_args__ = (
        Index("ix_rec_history_user_created", "user_id", "created_at"),
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "query_id": self.query_id,
            "recommended_product_details": self.recommended_product_details,
            "product_price": self.product_price,
            "product_attributes": self.product_attributes or {},
            "recommendation_explanation": self.recommendation_explanation,
            "recommendation_status": self.recommendation_status,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class AgentExecutionHistory(Base):
    """Log of individual agent steps, status transitions, and latencies for each query."""
    __tablename__ = "agent_execution_history"

    id = Column(String(36), primary_key=True, default=generate_uuid)
    user_id = Column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    query_id = Column(String(36), ForeignKey("user_queries.id", ondelete="CASCADE"), nullable=True, index=True)
    agent_name = Column(String(80), nullable=False)
    execution_status = Column(String(50), nullable=False)  # working, completed, failed
    start_time = Column(DateTime(timezone=True), default=utc_now, nullable=False)
    completion_time = Column(DateTime(timezone=True), nullable=True)
    error_info = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utc_now, nullable=False, index=True)

    # Relationships
    user = relationship("User", back_populates="activities")
    query = relationship("UserQuery", back_populates="agent_executions")

    __table_args__ = (
        Index("ix_agent_exec_user_query", "user_id", "query_id"),
    )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "query_id": self.query_id,
            "agent_name": self.agent_name,
            "execution_status": self.execution_status,
            "start_time": self.start_time.isoformat() if self.start_time else None,
            "completion_time": self.completion_time.isoformat() if self.completion_time else None,
            "error_info": self.error_info,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
