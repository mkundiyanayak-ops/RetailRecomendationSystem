import base64
import os
import sys
import time
from typing import Any, Dict, List, Optional
from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from starlette.responses import FileResponse, Response

try:
    from prometheus_client import generate_latest, CONTENT_TYPE_LATEST
    HAS_PROMETHEUS = True
except ImportError:
    HAS_PROMETHEUS = False

from agents.image_stub import (
    InvalidImageError,
    VisionConfigurationError,
    extract_bytes_and_mime,
    validate_image_bytes,
)
from config import settings
from llm.client import get_llm_client
from observability.logger import get_logger
from observability.metrics import PIPELINE_REQUESTS_TOTAL
from pipeline.conversational import ConversationalSession
from pipeline.runner import RetailRecommendationPipeline
from schemas.recommendation import RecommendationOutput
from db.database import get_db, init_db
from db.auth import get_optional_current_user
from db.models import User, UserQuery, RecommendationHistory, AgentExecutionHistory
from routers import auth as auth_router, history as history_router
from starlette.responses import StreamingResponse
import json

logger = get_logger("fastapi_server")

from contextlib import asynccontextmanager

pipeline_instance: Optional[RetailRecommendationPipeline] = None
session_instances: Dict[str, ConversationalSession] = {}
frontend_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "frontend")


@asynccontextmanager
async def lifespan(app: FastAPI):
    global pipeline_instance
    logger.info("Initializing database schema...")
    try:
        init_db()
        logger.info("Database schema initialized.")
    except Exception as dbe:
        logger.error(f"Database initialization error: {dbe}")

    logger.info("Starting Amazon Fashion 5-Agent Recommendation API...")
    pipeline_instance = RetailRecommendationPipeline()
    logger.info("Pipeline and recommendation core initialized.")
    print("\n" + "=" * 76)
    print(" [✓] Amazon Fashion 5-Agent API is ACTIVE on http://localhost:8000")
    print(" [✓] Frontend UI accessible at: http://localhost:8000/")
    if settings.enable_metrics_server:
        print(f" [✓] Prometheus Metrics active on: http://localhost:{settings.metrics_port}/metrics")
    print("=" * 76 + "\n", flush=True)
    yield


app = FastAPI(
    title="Amazon Fashion 5-Agent Retail Recommendation API",
    description="Explainable multi-agent recommendation engine powered by LangGraph, TF-IDF, and Amazon Fashion catalog.",
    version="2.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register Authentication and User History Routers
app.include_router(auth_router.router)
app.include_router(history_router.router)


class RecommendationRequest(BaseModel):
    query: Optional[str] = Field(default="", description="Natural language user shopping query", json_schema_extra={"example": "casual cotton t-shirt under 500 inr for Men"})
    image_path: Optional[str] = Field(default=None, description="Optional path to clothing image")
    image_base64: Optional[str] = Field(default=None, description="Optional base64 encoded clothing image")
    provider: Optional[str] = Field(default=None, description="LLM provider (gemini, mock, openai, ollama)")


class ChatRequest(BaseModel):
    session_id: str = Field(default="default_session", description="Session ID for conversational memory")
    message: Optional[str] = Field(default=None, description="User message text", json_schema_extra={"example": "show me comfortable lounge pants under 40 inr"})
    query: Optional[str] = Field(default=None, description="Optional message alias")
    image_path: Optional[str] = Field(default=None, description="Optional path to clothing image")
    image_base64: Optional[str] = Field(default=None, description="Optional base64 encoded clothing image")
    provider: Optional[str] = Field(default=None, description="LLM provider")


class ChatResponse(BaseModel):
    session_id: str
    reply: str
    recommendation: Optional[RecommendationOutput] = None


class ActionLogRequest(BaseModel):
    action: str = Field(..., description="User action identifier")
    details: Optional[str] = Field(default="", description="Context details of user action")
    timestamp: Optional[float] = Field(default=None, description="Client event timestamp")


@app.get("/health")
def health_check() -> Dict[str, Any]:
    return {
        "status": "healthy",
        "service": "agentic_retail_recommendation",
        "metrics_port": settings.metrics_port,
        "timestamp": time.time(),
    }


@app.post("/log_action")
def log_user_action(req: ActionLogRequest) -> Dict[str, str]:
    """Logs client user clicks and interactions live on the backend CLI terminal."""
    timestamp_str = time.strftime("%H:%M:%S", time.localtime(req.timestamp or time.time()))
    log_msg = f"[{timestamp_str}] [CLI ACTION LOG] >>> {req.action.upper()}: {req.details}"
    logger.info(log_msg)
    print(f"\033[96m{log_msg}\033[0m", flush=True)
    return {"status": "logged", "action": req.action}


@app.get("/classify_route")
def classify_route(query: str = Query(..., description="Shopping query to classify")) -> Dict[str, Any]:
    """Lightweight classifier predicting query complexity before executing expensive agent reasoning."""
    from pipeline.router import classify_query_complexity
    decision = classify_query_complexity(query)
    return decision.model_dump()


async def process_recommend_request(request: Request) -> RecommendationOutput:
    """Executes cascading router + dynamic agent dispatch for recommendation.
    Supports both JSON and multipart/form-data payloads.
    """
    global pipeline_instance
    content_type = request.headers.get("content-type", "")

    query_str: str = ""
    image_base64: Optional[str] = None
    image_path: Optional[str] = None
    provider: Optional[str] = None

    if "multipart/form-data" in content_type:
        form = await request.form()
        text_val = form.get("query") or form.get("message")
        query_str = str(text_val).strip() if text_val is not None else ""
        prov_val = form.get("provider")
        provider = str(prov_val) if prov_val else None

        img_file = form.get("image") or form.get("file") or form.get("image_file")
        if img_file and hasattr(img_file, "read"):
            img_bytes = await img_file.read()
            if img_bytes:
                is_valid, mime_type, err_msg = validate_image_bytes(
                    img_bytes,
                    max_size_bytes=settings.max_image_upload_size_bytes,
                )
                if not is_valid:
                    raise HTTPException(status_code=400, detail=err_msg)
                b64_str = base64.b64encode(img_bytes).decode("utf-8")
                image_base64 = f"data:{mime_type};base64,{b64_str}"
    else:
        try:
            body = await request.json()
        except Exception:
            body = {}
        if not body:
            try:
                form = await request.form()
                if form:
                    text_val = form.get("query") or form.get("message")
                    query_str = str(text_val).strip() if text_val is not None else ""
                    prov_val = form.get("provider")
                    provider = str(prov_val) if prov_val else None
                    img_file = form.get("image") or form.get("file") or form.get("image_file")
                    if img_file and hasattr(img_file, "read"):
                        img_bytes = await img_file.read()
                        if img_bytes:
                            is_valid, mime_type, err_msg = validate_image_bytes(
                                img_bytes,
                                max_size_bytes=settings.max_image_upload_size_bytes,
                            )
                            if is_valid:
                                b64_str = base64.b64encode(img_bytes).decode("utf-8")
                                image_base64 = f"data:{mime_type};base64,{b64_str}"
                    if not image_base64 and form.get("image_base64"):
                        image_base64 = str(form.get("image_base64"))
            except Exception:
                pass

        if body:
            text_val = body.get("query") or body.get("message")
            query_str = str(text_val).strip() if text_val is not None else ""
            prov_val = body.get("provider")
            provider = str(prov_val) if prov_val else None
            image_base64 = body.get("image_base64")
            image_path = body.get("image_path")

        if image_base64:
            try:
                b, _, _ = extract_bytes_and_mime(image_base64=image_base64)
                is_valid, _, err_msg = validate_image_bytes(
                    b,
                    max_size_bytes=settings.max_image_upload_size_bytes,
                )
                if not is_valid:
                    raise HTTPException(status_code=400, detail=err_msg)
            except InvalidImageError as e:
                raise HTTPException(status_code=400, detail=str(e))

    if not query_str and not image_base64 and not image_path:
        raise HTTPException(status_code=400, detail="At least one input (text query or image) is required.")

    cli_msg = f"[CLI EXECUTION] >>> Cascading Router Dispatched for Query: '{query_str}' (has_image={bool(image_base64 or image_path)}, Provider: {provider or settings.llm_provider})"
    print(f"\n\033[93m{cli_msg}\033[0m", flush=True)
    logger.info(cli_msg)

    try:
        if provider and provider != settings.llm_provider:
            custom_llm = get_llm_client(provider=provider)
            pipeline = RetailRecommendationPipeline(llm_client=custom_llm)
        else:
            pipeline = pipeline_instance or RetailRecommendationPipeline()

        rec = pipeline.run(
            query=query_str,
            image_path=image_path,
            image_base64=image_base64,
        )
        print(f"\033[92m[CLI ROUTE COMPLETE] >>> Executed Path: {rec.route_type.upper()} ({len(rec.executed_agents)} agent(s) executed: {', '.join(rec.executed_agents)})\033[0m", flush=True)
        return rec
    except (InvalidImageError, VisionConfigurationError) as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error during recommendation: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


def persist_recommendation_and_query(
    db: Session,
    user: Optional[User],
    query_str: str,
    rec: RecommendationOutput,
    intent: Optional[Any] = None,
) -> Dict[str, Optional[str]]:
    """Persists user query, grounded recommendation, and agent execution trace to database."""
    if not user:
        return {"query_id": None, "recommendation_id": None}

    try:
        import datetime
        budget = None
        category = None
        brand = None
        purpose = None
        other_prefs = {}

        if intent:
            if hasattr(intent, "budget_inr"):
                budget = intent.budget_inr
            elif isinstance(intent, dict):
                budget = intent.get("budget_inr")
            if hasattr(intent, "category"):
                category = intent.category
            elif isinstance(intent, dict):
                category = intent.get("category")
            if hasattr(intent, "purpose"):
                purpose = intent.purpose
            elif isinstance(intent, dict):
                purpose = intent.get("purpose")
            if hasattr(intent, "brand_preference"):
                brands = intent.brand_preference
                brand = brands[0] if (brands and len(brands) > 0) else None
            elif isinstance(intent, dict):
                brands = intent.get("brand_preference")
                brand = brands[0] if (brands and len(brands) > 0) else None
            if hasattr(intent, "spec_requirements"):
                other_prefs = getattr(intent.spec_requirements, "model_dump", lambda: intent.spec_requirements)()
            elif isinstance(intent, dict):
                other_prefs = intent.get("spec_requirements") or {}

        if not category and rec.top_recommendation:
            category = rec.top_recommendation.category
        if not brand and rec.top_recommendation:
            brand = rec.top_recommendation.brand

        query_record = UserQuery(
            user_id=user.id,
            original_query=query_str,
            budget=budget,
            product_category=category,
            preferred_brand=brand,
            intended_usage=purpose,
            other_preferences=other_prefs,
        )
        db.add(query_record)
        db.flush()

        confirmed_specs = []
        unverified_specs = []
        for evidence in rec.why_selected:
            ev_dict = evidence.model_dump() if hasattr(evidence, "model_dump") else dict(evidence)
            if ev_dict.get("verified", True):
                confirmed_specs.append(ev_dict)
            else:
                unverified_specs.append(ev_dict)

        top_dict = rec.top_recommendation.model_dump() if hasattr(rec.top_recommendation, "model_dump") else dict(rec.top_recommendation)
        product_attrs = {
            "specs": top_dict.get("specs", {}),
            "confirmed_attributes": confirmed_specs,
            "unverified_attributes": unverified_specs,
            "brand": top_dict.get("brand"),
            "category": top_dict.get("category"),
            "rating": top_dict.get("rating"),
        }

        rec_record = RecommendationHistory(
            user_id=user.id,
            query_id=query_record.id,
            recommended_product_details=top_dict,
            product_price=float(rec.price_inr or top_dict.get("price_inr", 0.0)),
            product_attributes=product_attrs,
            recommendation_explanation=rec.final_verdict,
            recommendation_status="completed",
        )
        db.add(rec_record)

        from pipeline.runner import AGENT_METADATA
        now = datetime.datetime.now(datetime.timezone.utc)
        for agent_key in rec.executed_agents:
            meta = AGENT_METADATA.get(agent_key, {})
            friendly_name = meta.get("name", agent_key.replace("_", " ").title())
            act = AgentExecutionHistory(
                user_id=user.id,
                query_id=query_record.id,
                agent_name=friendly_name,
                execution_status="completed",
                start_time=now,
                completion_time=now,
            )
            db.add(act)

        db.commit()
        db.refresh(query_record)
        db.refresh(rec_record)
        return {"query_id": query_record.id, "recommendation_id": rec_record.id}
    except Exception as dbe:
        db.rollback()
        logger.error(f"Failed to persist query/recommendation to DB: {dbe}", exc_info=True)
        return {"query_id": None, "recommendation_id": None}


@app.post("/recommend")
async def recommend(request: Request, db: Session = Depends(get_db)):
    """Executes recommendation pipeline via POST /recommend (supports JSON and Multipart Form-Data)."""
    return await api_recommendations(request=request, db=db)


@app.post("/api/recommend")
async def api_recommend(request: Request, db: Session = Depends(get_db)):
    """Executes recommendation pipeline via POST /api/recommend (supports JSON and Multipart Form-Data)."""
    return await api_recommendations(request=request, db=db)



@app.post("/api/recommendations")
async def api_recommendations(
    request: Request,
    db: Session = Depends(get_db),
):
    """Authenticated recommendation endpoint persisting queries and results to user history."""
    user = await get_optional_current_user(request=request, db=db)
    rec = await process_recommend_request(request)

    # Resolve query string
    query_str = ""
    try:
        content_type = request.headers.get("content-type", "")
        if "multipart/form-data" in content_type:
            pass  # processed in process_recommend_request
        else:
            body = await request.json()
            query_str = body.get("query") or body.get("message") or ""
    except Exception:
        pass

    db_ids = persist_recommendation_and_query(db=db, user=user, query_str=query_str, rec=rec)
    rec_dict = rec.model_dump()
    rec_dict["query_id"] = db_ids.get("query_id")
    rec_dict["recommendation_id"] = db_ids.get("recommendation_id")

    # Confirmed vs unverified attribute separation
    confirmed = [e for e in rec_dict.get("why_selected", []) if e.get("verified", True)]
    unverified = [e for e in rec_dict.get("why_selected", []) if not e.get("verified", True)]
    rec_dict["confirmed_attributes"] = confirmed
    rec_dict["unverified_attributes"] = unverified

    return rec_dict


@app.get("/api/recommendations/stream")
async def stream_recommendations(
    request: Request,
    query: str = Query(..., description="Fashion shopping query"),
    db: Session = Depends(get_db),
):
    """Streams sequential agent execution steps and grounded product recommendations via Server-Sent Events (SSE)."""
    import datetime
    clean_q = query.strip()
    if not clean_q:
        raise HTTPException(status_code=400, detail="Query cannot be empty.")

    user = await get_optional_current_user(request=request, db=db)
    pipeline = pipeline_instance or RetailRecommendationPipeline()

    async def event_generator():
        query_id = None
        if user:
            try:
                q_rec = UserQuery(user_id=user.id, original_query=clean_q)
                db.add(q_rec)
                db.commit()
                db.refresh(q_rec)
                query_id = q_rec.id
            except Exception as e:
                db.rollback()
                logger.error(f"Error creating query record for stream: {e}")

        try:
            for step_event in pipeline.run_stream(query=clean_q):
                ev_type = step_event.get("event", "message")
                if query_id:
                    step_event["query_id"] = query_id

                if ev_type == "agent_start" and user and query_id:
                    try:
                        act = AgentExecutionHistory(
                            user_id=user.id,
                            query_id=query_id,
                            agent_name=step_event.get("agent_name", "Agent"),
                            execution_status="working",
                            start_time=datetime.datetime.now(datetime.timezone.utc),
                        )
                        db.add(act)
                        db.commit()
                    except Exception:
                        db.rollback()

                elif ev_type == "agent_step" and user and query_id:
                    try:
                        act = (
                            db.query(AgentExecutionHistory)
                            .filter(
                                AgentExecutionHistory.query_id == query_id,
                                AgentExecutionHistory.agent_name == step_event.get("agent_name"),
                            )
                            .order_by(AgentExecutionHistory.start_time.desc())
                            .first()
                        )
                        if act:
                            act.execution_status = "completed"
                            act.completion_time = datetime.datetime.now(datetime.timezone.utc)
                        else:
                            act = AgentExecutionHistory(
                                user_id=user.id,
                                query_id=query_id,
                                agent_name=step_event.get("agent_name", "Agent"),
                                execution_status="completed",
                                start_time=datetime.datetime.now(datetime.timezone.utc),
                                completion_time=datetime.datetime.now(datetime.timezone.utc),
                            )
                            db.add(act)
                        db.commit()
                    except Exception:
                        db.rollback()

                elif ev_type == "complete":
                    rec = step_event.get("recommendation")
                    if rec:
                        confirmed = [e.model_dump() if hasattr(e, "model_dump") else dict(e) for e in rec.why_selected if getattr(e, "verified", True)]
                        unverified = [e.model_dump() if hasattr(e, "model_dump") else dict(e) for e in rec.why_selected if not getattr(e, "verified", True)]
                        top_dict = rec.top_recommendation.model_dump() if hasattr(rec.top_recommendation, "model_dump") else dict(rec.top_recommendation)
                        
                        step_event["confirmed_attributes"] = confirmed
                        step_event["unverified_attributes"] = unverified

                        if user and query_id:
                            try:
                                rec_record = RecommendationHistory(
                                    user_id=user.id,
                                    query_id=query_id,
                                    recommended_product_details=top_dict,
                                    product_price=float(rec.price_inr or top_dict.get("price_inr", 0.0)),
                                    product_attributes={"confirmed": confirmed, "unverified": unverified, "specs": top_dict.get("specs", {})},
                                    recommendation_explanation=rec.final_verdict,
                                    recommendation_status="completed",
                                )
                                db.add(rec_record)
                                db.commit()
                                step_event["recommendation_id"] = rec_record.id
                            except Exception as ex:
                                db.rollback()
                                logger.error(f"Error persisting recommendation in stream: {ex}")

                        step_event["recommendation"] = rec.model_dump() if hasattr(rec, "model_dump") else rec

                chunk = f"event: {ev_type}\ndata: {json.dumps(step_event)}\n\n"
                yield chunk

        except Exception as err:
            logger.error(f"Stream error: {err}", exc_info=True)
            err_data = json.dumps({"event": "error", "status": "Failed", "message": str(err)})
            yield f"event: error\ndata: {err_data}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


async def process_chat_request(request: Request) -> ChatResponse:
    """Multi-turn conversational recommendation assistant supporting text, image-only, and multimodal search.
    Supports both JSON and multipart/form-data payloads.
    """
    global session_instances
    content_type = request.headers.get("content-type", "")

    user_msg: str = ""
    session_id: str = "default_session"
    provider: Optional[str] = None
    img_b64: Optional[str] = None
    img_path: Optional[str] = None

    if "multipart/form-data" in content_type:
        form = await request.form()
        text_val = form.get("query") or form.get("message")
        user_msg = str(text_val).strip() if text_val is not None else ""
        session_id = str(form.get("session_id") or "default_session")
        prov_val = form.get("provider")
        provider = str(prov_val) if prov_val else None

        img_file = form.get("image") or form.get("file") or form.get("image_file")
        if img_file and hasattr(img_file, "read"):
            img_bytes = await img_file.read()
            if img_bytes:
                is_valid, mime_type, err_msg = validate_image_bytes(
                    img_bytes,
                    max_size_bytes=settings.max_image_upload_size_bytes,
                )
                if not is_valid:
                    raise HTTPException(status_code=400, detail=err_msg)
                b64_str = base64.b64encode(img_bytes).decode("utf-8")
                img_b64 = f"data:{mime_type};base64,{b64_str}"
    else:
        try:
            body = await request.json()
        except Exception:
            body = {}

        if not body:
            try:
                form = await request.form()
                if form:
                    text_val = form.get("query") or form.get("message")
                    user_msg = str(text_val).strip() if text_val is not None else ""
                    session_id = str(form.get("session_id") or "default_session")
                    prov_val = form.get("provider")
                    provider = str(prov_val) if prov_val else None
                    img_file = form.get("image") or form.get("file") or form.get("image_file")
                    if img_file and hasattr(img_file, "read"):
                        img_bytes = await img_file.read()
                        if img_bytes:
                            is_valid, mime_type, err_msg = validate_image_bytes(
                                img_bytes,
                                max_size_bytes=settings.max_image_upload_size_bytes,
                            )
                            if is_valid:
                                b64_str = base64.b64encode(img_bytes).decode("utf-8")
                                img_b64 = f"data:{mime_type};base64,{b64_str}"
                    if not img_b64 and form.get("image_base64"):
                        img_b64 = str(form.get("image_base64"))
            except Exception:
                pass

        if body:
            text_val = body.get("message") or body.get("query")
            user_msg = str(text_val).strip() if text_val is not None else ""
            session_id = str(body.get("session_id") or "default_session")
            prov_val = body.get("provider")
            provider = str(prov_val) if prov_val else None
            img_b64 = body.get("image_base64")
            img_path = body.get("image_path")

        if img_b64:
            try:
                b, _, _ = extract_bytes_and_mime(image_base64=img_b64)
                is_valid, _, err_msg = validate_image_bytes(
                    b,
                    max_size_bytes=settings.max_image_upload_size_bytes,
                )
                if not is_valid:
                    raise HTTPException(status_code=400, detail=err_msg)
            except InvalidImageError as e:
                raise HTTPException(status_code=400, detail=str(e))

    if not user_msg and not img_b64 and not img_path:
        raise HTTPException(status_code=400, detail="At least one input (text query or image) is required.")

    cli_msg = (
        f"[CLI CHAT] >>> Received Chat Message ({session_id}): '{user_msg}' "
        f"(has_image={bool(img_b64 or img_path)}, Provider: {provider or 'default'})"
    )
    print(f"\n\033[95m{cli_msg}\033[0m", flush=True)
    logger.info(cli_msg)

    if session_id not in session_instances:
        session_instances[session_id] = ConversationalSession(llm_provider=provider)
    elif provider and session_instances[session_id].provider_name != provider:
        session_instances[session_id] = ConversationalSession(llm_provider=provider)

    session = session_instances[session_id]
    try:
        reply = session.process_turn(
            user_input=user_msg,
            image_base64=img_b64,
            image_path=img_path,
        )
    except (InvalidImageError, VisionConfigurationError) as ve:
        raise HTTPException(status_code=400, detail=str(ve))
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error in chat turn: {e}", exc_info=True)
        reply = f"I encountered an issue processing your fashion request: {str(e)}. What items or budget do you have in mind?"

    return ChatResponse(
        session_id=session_id,
        reply=reply,
        recommendation=session.current_recommendation,
    )


@app.post("/chat", response_model=ChatResponse)
async def chat(request: Request) -> ChatResponse:
    """Multi-turn conversational recommendation assistant via POST /chat (supports JSON and Multipart Form-Data)."""
    return await process_chat_request(request)


@app.post("/api/chat", response_model=ChatResponse)
async def api_chat(request: Request) -> ChatResponse:
    """Multi-turn conversational recommendation assistant via POST /api/chat (supports JSON and Multipart Form-Data)."""
    return await process_chat_request(request)


@app.get("/catalog/search")
def search_catalog(
    category: Optional[str] = Query(None, description="Fashion category filter"),
    department: Optional[str] = Query(None, description="Department (Men, Women, Unisex, Kids)"),
    budget: Optional[float] = Query(None, description="Maximum budget price"),
    query: Optional[str] = Query(None, description="Keyword search query"),
    sort_by: Optional[str] = Query(None, description="Sort order: relevance, price_asc, price_desc, rating"),
    limit: int = Query(12, ge=1, le=50),
) -> List[Dict[str, Any]]:
    """Direct catalog search powered by Recommendation Core."""
    cli_msg = f"[CLI CATALOG SEARCH] >>> Filtering Catalog: Category={category}, Dept={department}, Budget={budget}, Query='{query}', Sort={sort_by}"
    print(f"\033[94m{cli_msg}\033[0m", flush=True)

    from models.recommendation_core import get_recommendation_engine
    engine = get_recommendation_engine()
    results = engine.recommend(
        category=category,
        department=department,
        budget=budget,
        query_text=query,
        top_k=limit,
    )

    if sort_by == "price_asc":
        results = sorted(results, key=lambda x: float(x.get("price", 0)))
    elif sort_by == "price_desc":
        results = sorted(results, key=lambda x: float(x.get("price", 0)), reverse=True)
    elif sort_by == "rating":
        results = sorted(results, key=lambda x: float(x.get("rating", 0)), reverse=True)

    return results


@app.get("/catalog/product/{product_id}")
def get_product_details(product_id: str) -> Dict[str, Any]:
    """Retrieves full catalog product specification and review highlights by ASIN / product_id."""
    from models.recommendation_core import get_recommendation_engine
    engine = get_recommendation_engine()
    df = engine.products_df
    if df.empty:
        raise HTTPException(status_code=404, detail="Catalog is empty.")

    match = df[df["product_id"] == product_id]
    if match.empty:
        # Check parent_asin if available
        if "parent_asin" in df.columns:
            match = df[df["parent_asin"] == product_id]
    if match.empty:
        raise HTTPException(status_code=404, detail=f"Product with ID '{product_id}' not found.")

    row = match.iloc[0]
    specs = row.get("specs") if isinstance(row.get("specs"), dict) else {}
    return {
        "product_id": str(row.get("product_id")),
        "product_name": str(row.get("title") or "Amazon Fashion Item"),
        "brand": str(row.get("brand") or "Amazon Fashion"),
        "category_name": str(row.get("category_name") or "Apparel & Fashion"),
        "department": str(row.get("department") or "Unisex"),
        "item_type": str(row.get("item_type") or "apparel"),
        "price": float(row.get("price") or 499.0),
        "list_price": float(row.get("listPrice") or row.get("price") or 599.0),
        "rating": float(row.get("rating") or row.get("stars") or 4.5),
        "reviews_count": int(row.get("reviews_count") or row.get("reviews") or 0),
        "description": str(row.get("description") or ""),
        "image_url": str(row.get("imgUrl") or ""),
        "product_url": str(row.get("productURL") or f"https://www.amazon.com/dp/{product_id}"),
        "specs": specs,
        "is_best_seller": bool(row.get("isBestSeller", False)),
    }


@app.get("/metrics")
def get_metrics():
    """Prometheus metrics endpoint (returns telemetry if available, else JSON status)."""
    if HAS_PROMETHEUS:
        try:
            return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)
        except Exception as e:
            return {"status": "error", "message": str(e)}
    return {"status": "disabled", "message": "Prometheus metrics are currently disabled or uninstalled."}


# Serve Frontend Web Application
if os.path.exists(frontend_dir):
    @app.get("/")
    def serve_frontend_root():
        index_file = os.path.join(frontend_dir, "index.html")
        if os.path.exists(index_file):
            return FileResponse(index_file)
        return {"message": "Frontend index.html not found"}

    app.mount("/", StaticFiles(directory=frontend_dir, html=True), name="frontend")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host=settings.api_host, port=settings.api_port)
