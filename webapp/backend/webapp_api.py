"""
OLIGOBOT WebApp - Main API Endpoints (FastAPI)
All WebApp backend endpoints for the Telegram PWA
"""

import json
import uuid
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional

from release import VERSION
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Body, UploadFile, File, Form, Header
from fastapi.responses import StreamingResponse, FileResponse
from pydantic import BaseModel, Field

from .auth import (
    security,
    validate_init_data,
    create_access_token,
    create_refresh_token,
    decode_token,
    get_current_user,
    get_current_user_optional,
    require_admin,
    require_expert,
    AuthResponse,
    TelegramUser,
    InitData,
    refresh_token_logic,
    is_admin,
    is_expert
)
from .sse import create_streaming_response, create_event_source_response, StreamingEngine
from .config import settings
from ..core.rag_engine import RAGEngine
from ..core.eadl import EADLEngine
from ..core.entity_graph import EntityGraph
from ..core.router import LLMRouter
from ..services.user_service import UserService
from ..services.subscription_service import SubscriptionService
from ..services.payment_service import PaymentService


# ==========================================
# Router
# ==========================================

router = APIRouter(prefix="/api/v1", tags=["WebApp"])


# ==========================================
# Request/Response Models
# ==========================================

class ValidateAuthRequest(BaseModel):
    init_data: str


class QueryRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=8000)
    context: List[Dict[str, Any]] = Field(default_factory=list)
    show_references: bool = True
    career_context: Optional[str] = None
    language: str = "fa"
    stream: bool = False


class QueryResponse(BaseModel):
    success: bool
    content: str
    references: List[Dict[str, Any]] = []
    eadl_meta: Optional[Dict[str, Any]] = None
    usage: Dict[str, int]
    intent: str = ""
    domain: str = ""
    confidence: float = 0.0


class ImageAnalyzeRequest(BaseModel):
    expected_category: Optional[str] = None


class DocumentAnalyzeRequest(BaseModel):
    pass


class FeedbackRequest(BaseModel):
    message_id: str
    rating: int = Field(..., ge=1, le=5)
    comment: Optional[str] = None


class CareerSelectRequest(BaseModel):
    career: str


class ProfileUpdateRequest(BaseModel):
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    language_code: Optional[str] = None
    preferences: Optional[Dict[str, Any]] = None


class EADLReviewRequest(BaseModel):
    verdict: str = Field(..., pattern="^(approved|rejected|needs_revision|APPROVE|REJECT|CORRECT|approve|reject|correct)$")
    comment: Optional[str] = ""


class PaymentCreateRequest(BaseModel):
    tier_id: Optional[str] = None
    tier: Optional[str] = None


class DevLoginRequest(BaseModel):
    user_id: int = 123456789
    first_name: str = "کاربر آزمایشی"
    username: str = "devuser"
    language_code: str = "fa"


class AdminUserTierRequest(BaseModel):
    user_id: int
    tier: str = Field(..., pattern="^(free|pro|enterprise|trial)$")
    duration_days: int = 30
    note: str = ""


class AdminOverrideRequest(BaseModel):
    user_id: int
    override_type: str = Field(..., pattern="^(bonus_queries|extended_trial|feature_access)$")
    expires_days: int = 30
    note: str = ""
    bonus_queries: int = 0


# ==========================================
# Services (lazy initialization)
# ==========================================

_rag_engine = None
_eadl_engine = None
_entity_graph = None
_llm_router = None
_user_service = None
_subscription_service = None
_payment_service = None


def get_rag_engine() -> RAGEngine:
    global _rag_engine
    if _rag_engine is None:
        _rag_engine = RAGEngine()
    return _rag_engine


def get_eadl_engine() -> EADLEngine:
    global _eadl_engine
    if _eadl_engine is None:
        _eadl_engine = EADLEngine()
    return _eadl_engine


def get_entity_graph() -> EntityGraph:
    global _entity_graph
    if _entity_graph is None:
        _entity_graph = EntityGraph()
    return _entity_graph


def get_llm_router() -> LLMRouter:
    global _llm_router
    if _llm_router is None:
        _llm_router = LLMRouter()
    return _llm_router


def get_user_service() -> UserService:
    global _user_service
    if _user_service is None:
        _user_service = UserService()
    return _user_service


def get_subscription_service() -> SubscriptionService:
    global _subscription_service
    if _subscription_service is None:
        _subscription_service = SubscriptionService()
    return _subscription_service


def get_payment_service() -> PaymentService:
    global _payment_service
    if _payment_service is None:
        _payment_service = PaymentService()
    return _payment_service


# ==========================================
# Health Check
# ==========================================

@router.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "version": VERSION,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "services": {
            "rag": "ok",
            "eadl": "ok",
            "entity_graph": "ok",
            "llm_router": "ok"
        }
    }


# ==========================================
# Authentication Endpoints
# ==========================================

@router.post("/auth/validate", response_model=AuthResponse)
async def validate_auth(request: ValidateAuthRequest):
    """Validate Telegram WebApp initData and return JWT token"""
    try:
        init_data = validate_init_data(request.init_data)

        if not init_data.user:
            raise HTTPException(status_code=401, detail="No user in initData")

        # Create access token
        access_token = create_access_token({
            "user_id": init_data.user.id,
            "username": init_data.user.username,
            "first_name": init_data.user.first_name,
            "language_code": init_data.user.language_code,
            "is_premium": init_data.user.is_premium
        })

        # Create refresh token
        refresh_token = create_refresh_token({
            "user_id": init_data.user.id,
            "username": init_data.user.username,
            "first_name": init_data.user.first_name,
            "language_code": init_data.user.language_code,
            "is_premium": init_data.user.is_premium
        })

        # Get or create user profile
        user_service = get_user_service()
        profile = await user_service.get_or_create_user(init_data.user)

        return AuthResponse(
            success=True,
            token=access_token,
            expires_in=24 * 3600,
            user=init_data.user,
            message="Authentication successful"
        )
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=401, detail=f"Authentication failed: {str(e)}")


@router.post("/auth/refresh", response_model=AuthResponse)
async def refresh_auth(
    credentials = Depends(security),
    x_telegram_init_data: Optional[str] = Header(None, alias="X-Telegram-Init-Data")
):
    """Refresh access token"""
    return await refresh_token_logic(credentials, x_telegram_init_data)


@router.post("/auth/logout")
async def logout(user: TelegramUser = Depends(get_current_user)):
    """Logout (client-side token removal, server-side optional blocklist)"""
    # In production, add token to blocklist
    return {"success": True, "message": "Logged out successfully"}


@router.post("/auth/dev-login", response_model=AuthResponse)
async def dev_login(request: DevLoginRequest = Body(default=DevLoginRequest())):
    """Development-only local login outside Telegram WebApp.

    Disabled unless WEBAPP_DEV_LOGIN=true is set explicitly. Never enable in
    production: this endpoint mints a token for any requested user id.
    """
    if not settings.WEBAPP_DEV_LOGIN:
        raise HTTPException(status_code=403, detail="Dev login disabled. Set WEBAPP_DEV_LOGIN=true in a local (non-production) environment to enable it.")

    tg_user = TelegramUser(
        id=request.user_id,
        first_name=request.first_name,
        username=request.username,
        language_code=request.language_code,
        is_premium=False,
    )
    access_token = create_access_token({
        "user_id": tg_user.id,
        "username": tg_user.username,
        "first_name": tg_user.first_name,
        "language_code": tg_user.language_code,
        "is_premium": False,
    })
    user_service = get_user_service()
    await user_service.get_or_create_user(tg_user)
    return AuthResponse(
        success=True,
        token=access_token,
        expires_in=24 * 3600,
        user=tg_user,
        message="Dev authentication successful",
    )


# ==========================================
# User Profile Endpoints
# ==========================================

@router.get("/user/profile")
async def get_profile(user: TelegramUser = Depends(get_current_user)):
    """Get current user profile"""
    user_service = get_user_service()
    profile = await user_service.get_profile(user.id)
    return profile


@router.patch("/user/profile")
async def update_profile(
    updates: ProfileUpdateRequest,
    user: TelegramUser = Depends(get_current_user)
):
    """Update user profile"""
    user_service = get_user_service()
    profile = await user_service.update_profile(user.id, updates.dict(exclude_unset=True))
    return profile


@router.get("/user/subscription")
async def get_subscription(user: TelegramUser = Depends(get_current_user)):
    """Get user subscription info"""
    sub_service = get_subscription_service()
    subscription = await sub_service.get_subscription(user.id)
    return subscription


@router.post("/user/career")
async def set_career(
    request: CareerSelectRequest,
    user: TelegramUser = Depends(get_current_user)
):
    """Set user career/specialization"""
    user_service = get_user_service()
    await user_service.set_career(user.id, request.career)
    return {"success": True, "career": request.career}


@router.get("/tiers")
async def get_tiers():
    """Get available subscription tiers"""
    sub_service = get_subscription_service()
    tiers = await sub_service.get_tiers()
    return tiers


# ==========================================
# Payment Endpoints
# ==========================================

@router.post("/payment/create")
async def create_payment(
    request: PaymentCreateRequest,
    user: TelegramUser = Depends(get_current_user)
):
    """Create payment for subscription upgrade"""
    tier_id = request.tier_id or request.tier
    if not tier_id:
        raise HTTPException(status_code=422, detail="tier or tier_id is required")
    payment_service = get_payment_service()
    payment = await payment_service.create_payment(user.id, tier_id)
    return payment


@router.post("/payment/verify")
async def verify_payment(
    authority: str = Body(..., embed=True),
    user: TelegramUser = Depends(get_current_user)
):
    """Verify payment callback"""
    payment_service = get_payment_service()
    result = await payment_service.verify_payment(user.id, authority)
    return result


@router.get("/payment/history")
async def get_payment_history(
    limit: int = Query(20, ge=1, le=100),
    user: TelegramUser = Depends(get_current_user)
):
    """Get payment history"""
    payment_service = get_payment_service()
    history = await payment_service.get_history(user.id, limit)
    return history


# ==========================================
# Chat / Query Endpoints
# ==========================================

@router.post("/query", response_model=QueryResponse)
async def send_query(
    request: QueryRequest,
    user: TelegramUser = Depends(get_current_user)
):
    """Send query (non-streaming)"""
    engine = StreamingEngine()

    # Collect full response
    full_content = ""
    metadata = {}
    references = []

    async for event in engine.stream_query(
        query=request.query,
        context=request.context,
        show_references=request.show_references,
        career_context=request.career_context,
        language=request.language,
        user_id=user.id
    ):
        if event.startswith("data: "):
            data_str = event[6:].strip()
            if data_str:
                try:
                    data = json.loads(data_str)
                    if data.get("type") == "token":
                        full_content += data.get("content", "")
                    elif data.get("type") == "metadata":
                        if data.get("meta"):
                            metadata.update(data["meta"])
                    elif data.get("type") == "complete":
                        references = data.get("references", [])
                        metadata.update(data)
                    elif data.get("type") == "error":
                        raise HTTPException(status_code=500, detail=data.get("content", "Unknown error"))
                except json.JSONDecodeError:
                    full_content += data_str

    return QueryResponse(
        success=True,
        content=full_content,
        references=references,
        eadl_meta=metadata.get("eadl_meta"),
        usage=metadata.get("usage", {}),
        intent=metadata.get("intent", ""),
        domain=metadata.get("domain", ""),
        confidence=metadata.get("confidence", 0.0)
    )


@router.get("/query/stream")
async def stream_query(
    request: Request,
    query: str = Query(..., min_length=1, max_length=8000),
    context: str = Query("[]"),
    show_references: str = Query("true"),
    career_context: Optional[str] = Query(None),
    language: str = Query("fa"),
    user: TelegramUser = Depends(get_current_user)
):
    """Stream query response via SSE"""
    try:
        context_list = json.loads(context)
    except json.JSONDecodeError:
        context_list = []

    show_refs = show_references.lower() == "true"

    return await create_streaming_response(
        request=request,
        query=query,
        context=context_list,
        show_references=show_refs,
        career_context=career_context,
        language=language,
        user_id=user.id
    )


# ==========================================
# Image Analysis Endpoints
# ==========================================

@router.post("/analyze-image")
async def analyze_image(
    request: Request,
    image: UploadFile = File(...),
    expected_category: Optional[str] = Form(None),
    user: TelegramUser = Depends(get_current_user)
):
    """Analyze uploaded image (lab results, slides, etc.)"""
    # Validate file type
    allowed_types = ["image/jpeg", "image/png", "image/webp", "image/heic"]
    if image.content_type not in allowed_types:
        raise HTTPException(status_code=400, detail="Invalid image type")

    # Validate file size
    content = await image.read()
    if len(content) > settings.MAX_IMAGE_SIZE:
        raise HTTPException(status_code=400, detail="Image too large")

    # Process image
    rag_engine = get_rag_engine()
    result = await rag_engine.analyze_image(
        image_data=content,
        mime_type=image.content_type,
        expected_category=expected_category,
        user_id=user.id
    )

    return result


@router.post("/upload/image")
async def upload_image(
    image: UploadFile = File(...),
    user: TelegramUser = Depends(get_current_user)
):
    """Upload image for later analysis"""
    allowed_types = ["image/jpeg", "image/png", "image/webp", "image/heic"]
    if image.content_type not in allowed_types:
        raise HTTPException(status_code=400, detail="Invalid image type")

    content = await image.read()
    if len(content) > settings.MAX_IMAGE_SIZE:
        raise HTTPException(status_code=400, detail="Image too large")

    # Store and return reference
    rag_engine = get_rag_engine()
    image_id = await rag_engine.store_image(content, image.content_type, user.id)

    return {"success": True, "image_id": image_id, "file_id": image_id, "url": f"/api/v1/images/{image_id}"}


@router.get("/images/{image_id}")
async def get_uploaded_image(image_id: str, user: TelegramUser = Depends(get_current_user)):
    """Serve stored uploaded image."""
    rag_engine = get_rag_engine()
    path = rag_engine.get_image_path(image_id)
    if not path:
        raise HTTPException(status_code=404, detail="Image not found")
    return FileResponse(path)


# ==========================================
# Document Analysis Endpoints
# ==========================================

@router.post("/analyze-document")
async def analyze_document(
    document: UploadFile = File(...),
    user: TelegramUser = Depends(get_current_user)
):
    """Analyze uploaded document (PDF, DOCX, TXT)"""
    allowed_types = [
        "application/pdf",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "text/plain"
    ]
    if document.content_type not in allowed_types:
        raise HTTPException(status_code=400, detail="Invalid document type")

    content = await document.read()
    if len(content) > settings.MAX_FILE_SIZE:
        raise HTTPException(status_code=400, detail="Document too large")

    rag_engine = get_rag_engine()
    result = await rag_engine.analyze_document(
        file_data=content,
        mime_type=document.content_type,
        filename=document.filename,
        user_id=user.id
    )

    return result


@router.post("/upload/document")
async def upload_document(
    document: UploadFile = File(...),
    user: TelegramUser = Depends(get_current_user)
):
    """Upload document for later analysis"""
    allowed_types = [
        "application/pdf",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "text/plain"
    ]
    if document.content_type not in allowed_types:
        raise HTTPException(status_code=400, detail="Invalid document type")

    content = await document.read()
    if len(content) > settings.MAX_FILE_SIZE:
        raise HTTPException(status_code=400, detail="Document too large")

    rag_engine = get_rag_engine()
    doc_id = await rag_engine.store_document(content, document.content_type, document.filename, user.id)
    extracted = rag_engine.extract_document_text(content, document.content_type, document.filename or "")

    return {
        "success": True,
        "document_id": doc_id,
        "file_id": doc_id,
        "extracted_text": extracted[:5000],
        "url": f"/api/v1/documents/{doc_id}"
    }


@router.get("/documents/{doc_id}")
async def get_uploaded_document(doc_id: str, user: TelegramUser = Depends(get_current_user)):
    """Serve stored uploaded document."""
    rag_engine = get_rag_engine()
    path = rag_engine.get_document_path(doc_id)
    if not path:
        raise HTTPException(status_code=404, detail="Document not found")
    return FileResponse(path)


# ==========================================
# EADL (Expert Panel) Endpoints
# ==========================================

@router.get("/eadl/pending")
async def get_pending_cases(
    limit: int = Query(20, ge=1, le=100),
    user: TelegramUser = Depends(require_expert)
):
    """Get pending EADL cases for review"""
    eadl_engine = get_eadl_engine()
    cases = await eadl_engine.get_pending_cases(user.id, limit)
    return cases


@router.get("/eadl/cases/{case_id}")
async def get_case(
    case_id: str,
    user: TelegramUser = Depends(require_expert)
):
    """Get EADL case details"""
    eadl_engine = get_eadl_engine()
    case = await eadl_engine.get_case(case_id)
    if not case:
        raise HTTPException(status_code=404, detail="Case not found")
    return case


@router.post("/eadl/cases/{case_id}/review")
async def submit_review(
    case_id: str,
    request: EADLReviewRequest,
    user: TelegramUser = Depends(require_expert)
):
    """Submit expert review for EADL case"""
    eadl_engine = get_eadl_engine()
    result = await eadl_engine.submit_review(
        case_id=case_id,
        expert_id=user.id,
        verdict=request.verdict,
        comment=request.comment
    )
    return result


@router.get("/eadl/stats")
async def get_eadl_stats(user: TelegramUser = Depends(require_expert)):
    """Get EADL statistics for expert"""
    eadl_engine = get_eadl_engine()
    stats = await eadl_engine.get_expert_stats(user.id)
    return stats


@router.post("/eadl/request-access")
async def request_eadl_access(
    user_info: Dict[str, Any] = Body(...),
    user: TelegramUser = Depends(get_current_user)
):
    """Request access to EADL expert panel"""
    eadl_engine = get_eadl_engine()
    result = await eadl_engine.request_access(user.id, user_info)
    return result


# ==========================================
# Feedback Endpoints
# ==========================================

@router.post("/feedback")
async def submit_feedback(
    request: FeedbackRequest,
    user: TelegramUser = Depends(get_current_user)
):
    """Submit feedback for a message"""
    user_service = get_user_service()
    await user_service.submit_feedback(user.id, request.message_id, request.rating, request.comment)
    return {"success": True, "message": "Feedback submitted"}


# ==========================================
# Admin Endpoints
# ==========================================

@router.get("/admin/stats")
async def get_admin_stats(user: TelegramUser = Depends(require_admin)):
    """Get admin dashboard statistics"""
    user_service = get_user_service()
    sub_service = get_subscription_service()
    eadl_engine = get_eadl_engine()

    stats = {
        "users": await user_service.get_stats(),
        "subscriptions": await sub_service.get_stats(),
        "eadl": await eadl_engine.get_admin_stats(),
        "queries_today": await user_service.get_queries_today(),
        "revenue": await sub_service.get_revenue_stats()
    }
    return stats


@router.get("/admin/users")
async def get_admin_users(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    search: Optional[str] = Query(None),
    tier: Optional[str] = Query(None),
    user: TelegramUser = Depends(require_admin)
):
    """Get paginated user list for admin"""
    user_service = get_user_service()
    users = await user_service.get_users(page, limit, search, tier)
    return users


@router.post("/admin/subscription/set")
async def admin_set_user_tier(
    request: AdminUserTierRequest,
    user: TelegramUser = Depends(require_admin)
):
    """Set user subscription tier (admin)"""
    sub_service = get_subscription_service()
    result = await sub_service.set_user_tier(
        request.user_id,
        request.tier,
        request.duration_days,
        request.note,
        admin_id=user.id
    )
    return result


@router.post("/admin/override/set")
async def admin_set_override(
    request: AdminOverrideRequest,
    user: TelegramUser = Depends(require_admin)
):
    """Set user override (admin)"""
    user_service = get_user_service()
    result = await user_service.set_override(
        request.user_id,
        request.override_type,
        request.expires_days,
        request.note,
        request.bonus_queries,
        admin_id=user.id
    )
    return result


# ==========================================
# Search / Entity Graph Endpoints
# ==========================================

@router.get("/search")
async def search_knowledge(
    q: str = Query(..., min_length=2, max_length=500),
    type: Optional[str] = Query(None),
    limit: int = Query(10, ge=1, le=50),
    user: TelegramUser = Depends(get_current_user_optional)
):
    """Search knowledge base"""
    rag_engine = get_rag_engine()
    user_id = user.id if user else None
    results = await rag_engine.search(q, type, limit, user_id)
    return results


@router.get("/entities/{entity_id}")
async def get_entity(
    entity_id: str,
    user: TelegramUser = Depends(get_current_user_optional)
):
    """Get entity details"""
    entity_graph = get_entity_graph()
    entity = await entity_graph.get_entity(entity_id)
    if not entity:
        raise HTTPException(status_code=404, detail="Entity not found")
    return entity


@router.get("/entities/{entity_id}/graph")
async def get_entity_graph_endpoint(
    entity_id: str,
    depth: int = Query(2, ge=1, le=4),
    user: TelegramUser = Depends(get_current_user_optional)
):
    """Get entity graph visualization data"""
    entity_graph = get_entity_graph()
    graph = await entity_graph.get_graph(entity_id, depth)
    return graph


# ==========================================
# Preferences
# ==========================================

@router.get("/preferences")
async def get_preferences(user: TelegramUser = Depends(get_current_user)):
    """Get user preferences"""
    user_service = get_user_service()
    prefs = await user_service.get_preferences(user.id)
    return prefs


@router.patch("/preferences")
async def update_preferences(
    preferences: Dict[str, Any],
    user: TelegramUser = Depends(get_current_user)
):
    """Update user preferences"""
    user_service = get_user_service()
    await user_service.update_preferences(user.id, preferences)
    return {"success": True}


# ==========================================
# Export
# ==========================================

__all__ = ['router']