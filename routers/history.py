"""Router for managing User Queries, Recommendation History, and Agent Execution Statuses."""
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from db.database import get_db
from db.models import User, UserQuery, RecommendationHistory, AgentExecutionHistory
from db.auth import get_current_user
from schemas.history import (
    UserQueryCreate,
    UserQueryResponse,
    RecommendationHistoryResponse,
    AgentStatusResponse,
    AgentStatusItem,
)
from observability.logger import get_logger

logger = get_logger("history_router")
router = APIRouter(prefix="/api", tags=["History & Queries"])


# 1. User Queries Endpoints

@router.post("/queries", response_model=UserQueryResponse, status_code=status.HTTP_201_CREATED)
def create_user_query(
    req: UserQueryCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Saves a user search query."""
    clean_q = req.query.strip()
    if not clean_q:
        raise HTTPException(status_code=400, detail="Query cannot be empty.")

    query_record = UserQuery(
        user_id=current_user.id,
        original_query=clean_q,
        budget=req.budget,
        product_category=req.product_category,
        preferred_brand=req.preferred_brand,
        intended_usage=req.intended_usage,
        other_preferences=req.other_preferences or {},
    )
    db.add(query_record)
    db.commit()
    db.refresh(query_record)

    return UserQueryResponse(
        id=query_record.id,
        user_id=query_record.user_id,
        original_query=query_record.original_query,
        budget=query_record.budget,
        product_category=query_record.product_category,
        preferred_brand=query_record.preferred_brand,
        intended_usage=query_record.intended_usage,
        other_preferences=query_record.other_preferences,
        created_at=query_record.created_at.isoformat() if query_record.created_at else None,
        has_recommendation=False,
    )


@router.get("/queries", response_model=List[UserQueryResponse])
def get_user_queries(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Lists search history for the authenticated user."""
    queries = (
        db.query(UserQuery)
        .filter(UserQuery.user_id == current_user.id)
        .order_by(UserQuery.created_at.desc())
        .limit(100)
        .all()
    )

    results = []
    for q in queries:
        rec = db.query(RecommendationHistory).filter(RecommendationHistory.query_id == q.id).first()
        results.append(
            UserQueryResponse(
                id=q.id,
                user_id=q.user_id,
                original_query=q.original_query,
                budget=q.budget,
                product_category=q.product_category,
                preferred_brand=q.preferred_brand,
                intended_usage=q.intended_usage,
                other_preferences=q.other_preferences or {},
                created_at=q.created_at.isoformat() if q.created_at else None,
                has_recommendation=bool(rec),
                recommendation_id=rec.id if rec else None,
            )
        )
    return results


@router.get("/queries/{query_id}", response_model=UserQueryResponse)
def get_user_query_by_id(
    query_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Gets details for a specific query belonging to the authenticated user."""
    q = (
        db.query(UserQuery)
        .filter(UserQuery.id == query_id, UserQuery.user_id == current_user.id)
        .first()
    )
    if not q:
        raise HTTPException(status_code=404, detail="Query not found.")

    rec = db.query(RecommendationHistory).filter(RecommendationHistory.query_id == q.id).first()
    return UserQueryResponse(
        id=q.id,
        user_id=q.user_id,
        original_query=q.original_query,
        budget=q.budget,
        product_category=q.product_category,
        preferred_brand=q.preferred_brand,
        intended_usage=q.intended_usage,
        other_preferences=q.other_preferences or {},
        created_at=q.created_at.isoformat() if q.created_at else None,
        has_recommendation=bool(rec),
        recommendation_id=rec.id if rec else None,
    )


@router.delete("/queries/{query_id}")
def delete_user_query(
    query_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Deletes a query and its associated recommendation from the user's history."""
    q = (
        db.query(UserQuery)
        .filter(UserQuery.id == query_id, UserQuery.user_id == current_user.id)
        .first()
    )
    if not q:
        raise HTTPException(status_code=404, detail="Query not found or does not belong to you.")

    db.delete(q)
    db.commit()
    logger.info(f"User {current_user.email} deleted query {query_id}")
    return {"status": "success", "message": "Query deleted successfully."}


# 2. Recommendation History Endpoints

@router.get("/recommendations/history", response_model=List[RecommendationHistoryResponse])
def get_recommendation_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Returns all saved recommendations for the authenticated user."""
    recs = (
        db.query(RecommendationHistory)
        .filter(RecommendationHistory.user_id == current_user.id)
        .order_by(RecommendationHistory.created_at.desc())
        .limit(100)
        .all()
    )

    results = []
    for r in recs:
        q_text = r.query.original_query if r.query else None
        results.append(
            RecommendationHistoryResponse(
                id=r.id,
                user_id=r.user_id,
                query_id=r.query_id,
                original_query=q_text,
                recommended_product_details=r.recommended_product_details or {},
                product_price=r.product_price,
                product_attributes=r.product_attributes or {},
                recommendation_explanation=r.recommendation_explanation,
                recommendation_status=r.recommendation_status,
                created_at=r.created_at.isoformat() if r.created_at else None,
            )
        )
    return results


@router.get("/recommendations/{recommendation_id}", response_model=RecommendationHistoryResponse)
def get_recommendation_by_id(
    recommendation_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Returns full details and explanation for a specific saved recommendation."""
    r = (
        db.query(RecommendationHistory)
        .filter(RecommendationHistory.id == recommendation_id, RecommendationHistory.user_id == current_user.id)
        .first()
    )
    if not r:
        raise HTTPException(status_code=404, detail="Recommendation not found or does not belong to you.")

    q_text = r.query.original_query if r.query else None
    return RecommendationHistoryResponse(
        id=r.id,
        user_id=r.user_id,
        query_id=r.query_id,
        original_query=q_text,
        recommended_product_details=r.recommended_product_details or {},
        product_price=r.product_price,
        product_attributes=r.product_attributes or {},
        recommendation_explanation=r.recommendation_explanation,
        recommendation_status=r.recommendation_status,
        created_at=r.created_at.isoformat() if r.created_at else None,
    )


# 3. Agent Execution Status Endpoint

@router.get("/agents/status/{query_id}", response_model=AgentStatusResponse)
def get_agent_status_by_query_id(
    query_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Returns sequential execution history of agents for a given query."""
    q = (
        db.query(UserQuery)
        .filter(UserQuery.id == query_id, UserQuery.user_id == current_user.id)
        .first()
    )
    if not q:
        raise HTTPException(status_code=404, detail="Query not found.")

    activities = (
        db.query(AgentExecutionHistory)
        .filter(AgentExecutionHistory.query_id == query_id)
        .order_by(AgentExecutionHistory.start_time.asc())
        .all()
    )

    items = [
        AgentStatusItem(
            id=act.id,
            agent_name=act.agent_name,
            execution_status=act.execution_status,
            start_time=act.start_time.isoformat() if act.start_time else None,
            completion_time=act.completion_time.isoformat() if act.completion_time else None,
            error_info=act.error_info,
            created_at=act.created_at.isoformat() if act.created_at else None,
        )
        for act in activities
    ]

    return AgentStatusResponse(query_id=query_id, statuses=items)
