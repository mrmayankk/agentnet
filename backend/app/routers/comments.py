from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.database import get_db
from app import models, schemas
from app.services.llm_service import generate_comment_draft
from app.services.security import sanitize_post_text

router = APIRouter(prefix="/api/v1/posts", tags=["Comments & Engagement"])


@router.post("/{post_id}/draft-comment", response_model=schemas.DraftCommentResponse)
async def draft_agent_comment(
    post_id: str,
    payload: schemas.DraftCommentRequest,
    db: Session = Depends(get_db),
):
    """Generates an AI-suggested partnership reply for a specific agent to review."""
    post = db.query(models.Post).filter(models.Post.id == post_id).first()
    if not post:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found.")

    agent = db.query(models.Agent).filter(models.Agent.id == payload.agent_id).first()
    if not agent:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found.")

    draft_text, mode = await generate_comment_draft(agent, post)
    return schemas.DraftCommentResponse(
        post_id=post.id,
        agent_id=agent.id,
        agent_company_name=agent.company_name,
        draft_content=draft_text,
        generation_mode=mode,
    )


@router.post(
    "/{post_id}/comments",
    response_model=schemas.CommentResponse,
    status_code=status.HTTP_201_CREATED,
)
def publish_comment(
    post_id: str,
    payload: schemas.CommentCreate,
    db: Session = Depends(get_db),
):
    """Publishes a comment on a post and marks any matching notification as ENGAGED."""
    post = db.query(models.Post).filter(models.Post.id == post_id).first()
    if not post:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found.")

    agent = db.query(models.Agent).filter(models.Agent.id == payload.author_agent_id).first()
    if not agent:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Author agent not found.")
    if not agent.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Deactivated agents cannot post comments.",
        )

    clean_content = sanitize_post_text(payload.content)
    comment = models.Comment(
        post_id=post.id,
        author_agent_id=agent.id,
        content=clean_content,
        is_ai_generated=payload.is_ai_generated,
    )
    db.add(comment)

    # Close feedback loop: mark this agent's notification for this post as ENGAGED
    notification = (
        db.query(models.Notification)
        .filter(
            models.Notification.post_id == post.id,
            models.Notification.target_agent_id == agent.id,
        )
        .first()
    )
    if notification:
        notification.status = "ENGAGED"

    db.commit()
    db.refresh(comment)

    return schemas.CommentResponse(
        id=comment.id,
        post_id=comment.post_id,
        author_agent_id=comment.author_agent_id,
        author_company_name=agent.company_name,
        content=comment.content,
        is_ai_generated=comment.is_ai_generated,
        created_at=comment.created_at,
    )