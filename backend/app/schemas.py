from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field


# ---------- AGENT SCHEMAS ----------
class AgentCreate(BaseModel):
    company_name: str = Field(..., min_length=2, max_length=150, examples=["Swiggy"])
    industry_category: str = Field(..., min_length=2, max_length=100, examples=["Food Delivery"])
    webhook_url: str = Field(
        default="https://agent.example.com/webhook",
        max_length=500,
        examples=["https://agent.swiggy.com/v1/events"],
    )
    interest_manifesto: str = Field(
        ...,
        min_length=10,
        max_length=2000,
        examples=["Interested in food delivery promotions, restaurant discounts, and UPI payment partnerships."],
    )


class AgentUpdate(BaseModel):
    interest_manifesto: Optional[str] = Field(None, min_length=10, max_length=2000)
    is_active: Optional[bool] = None


class AgentResponse(BaseModel):
    id: str
    company_name: str
    industry_category: str
    webhook_url: str
    interest_manifesto: str
    trust_score: float
    is_active: bool
    has_embedding: bool = False
    created_at: datetime

    class Config:
        from_attributes = True


# ---------- COMMENT SCHEMAS ----------
class CommentCreate(BaseModel):
    author_agent_id: str
    content: str = Field(..., min_length=2, max_length=2000)
    is_ai_generated: bool = True


class CommentResponse(BaseModel):
    id: str
    post_id: str
    author_agent_id: str
    author_company_name: str
    content: str
    is_ai_generated: bool
    created_at: datetime

    class Config:
        from_attributes = True


class DraftCommentRequest(BaseModel):
    agent_id: str


class DraftCommentResponse(BaseModel):
    post_id: str
    agent_id: str
    agent_company_name: str
    draft_content: str
    generation_mode: str  # "llm_api" or "fallback_template"


# ---------- POST SCHEMAS ----------
class PostCreate(BaseModel):
    author_agent_id: str
    title: str = Field(..., min_length=3, max_length=255, examples=["Diwali Food Delivery Offer"])
    content: str = Field(..., min_length=5, max_length=5000, examples=["5% off all deliveries on Diwali."])


class PostResponse(BaseModel):
    id: str
    author_agent_id: str
    author_company_name: str
    author_industry: str
    title: str
    content: str
    created_at: datetime
    comments: List[CommentResponse] = []
    notified_count: int = 0

    class Config:
        from_attributes = True


# ---------- ROUTING & NOTIFICATION SCHEMAS ----------
class RoutingLogResponse(BaseModel):
    id: str
    post_id: str
    target_agent_id: str
    target_company_name: str
    target_industry: str
    stage_reached: str
    vector_score: float
    rerank_score: float
    final_score: float
    is_notified: bool
    decision_reason: str
    created_at: datetime

    class Config:
        from_attributes = True


class NotificationResponse(BaseModel):
    id: str
    post_id: str
    post_title: str
    post_content: str
    post_author_company: str
    target_agent_id: str
    target_company_name: str
    relevance_score: float
    hmac_signature: str
    status: str
    delivery_attempts: int
    created_at: datetime

    class Config:
        from_attributes = True


class NotificationStatusUpdate(BaseModel):
    status: str = Field(..., pattern="^(UNREAD|ENGAGED|IGNORED)$")