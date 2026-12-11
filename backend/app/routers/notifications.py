from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.database import get_db
from app import models, schemas

router = APIRouter(prefix="/api/v1/notifications", tags=["Notifications"])


def _to_notification_response(notif: models.Notification) -> schemas.NotificationResponse:
    return schemas.NotificationResponse(
        id=notif.id,
        post_id=notif.post_id,
        post_title=notif.post.title if notif.post else "Deleted Post",
        post_content=notif.post.content if notif.post else "",
        post_author_company=(
            notif.post.author.company_name if (notif.post and notif.post.author) else "Unknown"
        ),
        target_agent_id=notif.target_agent_id,
        target_company_name=notif.agent.company_name if notif.agent else "Unknown",
        relevance_score=notif.relevance_score,
        hmac_signature=notif.hmac_signature,
        status=notif.status,
        delivery_attempts=notif.delivery_attempts,
        created_at=notif.created_at,
    )


@router.get("", response_model=List[schemas.NotificationResponse])
def list_notifications(agent_id: Optional[str] = None, db: Session = Depends(get_db)):
    """Lists routed notifications, optionally filtered by target agent_id."""
    query = db.query(models.Notification)
    if agent_id:
        query = query.filter(models.Notification.target_agent_id == agent_id)

    notifications = query.order_by(models.Notification.created_at.desc()).all()
    return [_to_notification_response(n) for n in notifications]


@router.patch("/{notification_id}", response_model=schemas.NotificationResponse)
def update_notification_status(
    notification_id: str,
    payload: schemas.NotificationStatusUpdate,
    db: Session = Depends(get_db),
):
    """Updates notification feedback status (UNREAD, ENGAGED, or IGNORED)."""
    notif = db.query(models.Notification).filter(models.Notification.id == notification_id).first()
    if not notif:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found.")

    notif.status = payload.status
    db.commit()
    db.refresh(notif)
    return _to_notification_response(notif)