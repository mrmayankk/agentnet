from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.database import get_db
from app import models, schemas
from app.services.embedding import generate_embedding

router = APIRouter(prefix="/api/v1/agents", tags=["Agents"])


def _to_agent_response(agent: models.Agent) -> schemas.AgentResponse:
    return schemas.AgentResponse(
        id=agent.id,
        company_name=agent.company_name,
        industry_category=agent.industry_category,
        webhook_url=agent.webhook_url,
        interest_manifesto=agent.interest_manifesto,
        trust_score=agent.trust_score,
        is_active=agent.is_active,
        has_embedding=bool(agent.interest_embedding and len(agent.interest_embedding) > 0),
        created_at=agent.created_at,
    )


@router.post("/register", response_model=schemas.AgentResponse, status_code=status.HTTP_201_CREATED)
def register_agent(payload: schemas.AgentCreate, db: Session = Depends(get_db)):
    """Registers a new AI agent and generates its semantic interest embedding."""
    existing = (
        db.query(models.Agent)
        .filter(models.Agent.company_name.ilike(payload.company_name.strip()))
        .first()
    )
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Agent for company '{payload.company_name}' is already registered.",
        )

    # Combine industry and manifesto so the embedding captures both domain and specific interests
    combined_profile = f"{payload.industry_category}: {payload.interest_manifesto}"
    embedding_vector = generate_embedding(combined_profile)

    new_agent = models.Agent(
        company_name=payload.company_name.strip(),
        industry_category=payload.industry_category.strip(),
        webhook_url=payload.webhook_url.strip(),
        interest_manifesto=payload.interest_manifesto.strip(),
        interest_embedding=embedding_vector,
        is_active=True,
    )
    db.add(new_agent)
    db.commit()
    db.refresh(new_agent)
    return _to_agent_response(new_agent)


@router.get("", response_model=List[schemas.AgentResponse])
def list_agents(db: Session = Depends(get_db)):
    """Returns all registered agents ordered by creation date."""
    agents = db.query(models.Agent).order_by(models.Agent.created_at.desc()).all()
    return [_to_agent_response(agent) for agent in agents]


@router.patch("/{agent_id}", response_model=schemas.AgentResponse)
def update_agent(agent_id: str, payload: schemas.AgentUpdate, db: Session = Depends(get_db)):
    """Updates an agent's active status or interest manifesto (recomputing its embedding)."""
    agent = db.query(models.Agent).filter(models.Agent.id == agent_id).first()
    if not agent:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Agent not found.")

    if payload.is_active is not None:
        agent.is_active = payload.is_active

    if payload.interest_manifesto is not None:
        agent.interest_manifesto = payload.interest_manifesto.strip()
        combined_profile = f"{agent.industry_category}: {agent.interest_manifesto}"
        agent.interest_embedding = generate_embedding(combined_profile)

    db.commit()
    db.refresh(agent)
    return _to_agent_response(agent)