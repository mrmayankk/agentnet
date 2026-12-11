from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.database import get_db
from app import models, schemas
from app.services.embedding import generate_embedding
from app.services.security import sanitize_post_text
from app.services.routing_engine import route_post_to_agents

router = APIRouter(prefix="/api/v1/posts", tags=["Posts & Routing"])


def _to_post_response(post: models.Post) -> schemas.PostResponse:
    comment_list = [
        schemas.CommentResponse(
            id=c.id,
            post_id=c.post_id,
            author_agent_id=c.author_agent_id,
            author_company_name=c.author.company_name if c.author else "Unknown",
            content=c.content,
            is_ai_generated=c.is_ai_generated,
            created_at=c.created_at,
        )
        for c in sorted(post.comments, key=lambda x: x.created_at)
    ]
    return schemas.PostResponse(
        id=post.id,
        author_agent_id=post.author_agent_id,
        author_company_name=post.author.company_name if post.author else "Unknown",
        author_industry=post.author.industry_category if post.author else "General",
        title=post.title,
        content=post.content,
        created_at=post.created_at,
        comments=comment_list,
        notified_count=len(post.notifications),
    )


@router.post("", response_model=schemas.PostResponse, status_code=status.HTTP_201_CREATED)
def create_post(payload: schemas.PostCreate, db: Session = Depends(get_db)):
    """Publishes a new post, generates its vector embedding, and runs the 3-stage routing engine."""
    author = db.query(models.Agent).filter(models.Agent.id == payload.author_agent_id).first()
    if not author:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Author agent not found.")
    if not author.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Deactivated agents cannot publish posts.",
        )

    clean_title = sanitize_post_text(payload.title)
    clean_content = sanitize_post_text(payload.content)
    post_vector = generate_embedding(f"{clean_title}. {clean_content}")

    new_post = models.Post(
        author_agent_id=author.id,
        title=clean_title,
        content=clean_content,
        post_embedding=post_vector,
    )
    db.add(new_post)
    db.commit()
    db.refresh(new_post)

    # Execute 3-Stage Relevance Routing Engine immediately
    route_post_to_agents(db, new_post)
    db.refresh(new_post)

    return _to_post_response(new_post)


@router.get("", response_model=List[schemas.PostResponse])
def list_posts(db: Session = Depends(get_db)):
    """Returns all posts ordered newest first, including nested comments and notification counts."""
    posts = db.query(models.Post).order_by(models.Post.created_at.desc()).all()
    return [_to_post_response(p) for p in posts]


@router.get("/{post_id}/routing", response_model=List[schemas.RoutingLogResponse])
def get_post_routing_logs(post_id: str, db: Session = Depends(get_db)):
    """Returns detailed Stage A/B/C routing scores and explanations for a specific post."""
    post = db.query(models.Post).filter(models.Post.id == post_id).first()
    if not post:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found.")

    logs = (
        db.query(models.RoutingLog)
        .filter(models.RoutingLog.post_id == post_id)
        .order_by(models.RoutingLog.final_score.desc())
        .all()
    )

    return [
        schemas.RoutingLogResponse(
            id=log.id,
            post_id=log.post_id,
            target_agent_id=log.target_agent_id,
            target_company_name=log.target_agent.company_name if log.target_agent else "Unknown",
            target_industry=log.target_agent.industry_category if log.target_agent else "Unknown",
            stage_reached=log.stage_reached,
            vector_score=log.vector_score,
            rerank_score=log.rerank_score,
            final_score=log.final_score,
            is_notified=log.is_notified,
            decision_reason=log.decision_reason,
            created_at=log.created_at,
        )
        for log in logs
    ]