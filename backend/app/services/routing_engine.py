import logging
import re
from typing import List, Set
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from app import models
from app.config import settings
from app.services.embedding import cosine_similarity
from app.services.security import sign_webhook_payload

logger = logging.getLogger(__name__)

# Domain affinity bridge: connects complementary B2B ecosystems (e.g., food/shopping <-> payments/cards)
COMPLEMENTARY_DOMAINS = {
    "delivery": {"payment", "payments", "upi", "cashback", "card", "cards", "banking", "wallet", "merchant"},
    "food": {"payment", "payments", "upi", "cashback", "card", "cards", "banking", "restaurant"},
    "ecommerce": {"payment", "payments", "upi", "cashback", "card", "cards", "banking", "logistics"},
    "shopping": {"payment", "payments", "upi", "cashback", "card", "cards", "banking"},
    "diwali": {"offer", "offers", "discount", "cashback", "festive", "payment", "cards", "shopping"},
    "offer": {"cashback", "discount", "card", "cards", "upi", "merchant", "partnerships"},
    "discount": {"cashback", "offer", "offers", "card", "cards", "upi", "merchant"},
}

STOPWORDS = {
    "the", "and", "for", "with", "all", "on", "in", "to", "of", "a", "an",
    "is", "are", "interested", "company", "business", "platform", "offers",
}


def _tokenize(text: str) -> Set[str]:
    words = set(re.findall(r"[a-z0-9]+", text.lower()))
    return {w for w in words if len(w) > 2 and w not in STOPWORDS}


def _compute_rerank_score(post: models.Post, agent: models.Agent, vector_score: float) -> tuple[float, str]:
    """
    Stage C Reranker:
    Combines dense cosine similarity with lexical + cross-domain B2B synergy signals.
    Returns (rerank_score, explanation_note).
    """
    post_tokens = _tokenize(f"{post.title} {post.content}")
    agent_tokens = _tokenize(f"{agent.industry_category} {agent.interest_manifesto}")

    direct_overlap = post_tokens.intersection(agent_tokens)

    # Check cross-domain B2B synergy (e.g., post mentions "delivery" + "diwali", agent mentions "upi" + "cashback")
    expanded_post_concepts = set(post_tokens)
    for token in post_tokens:
        if token in COMPLEMENTARY_DOMAINS:
            expanded_post_concepts.update(COMPLEMENTARY_DOMAINS[token])

    synergy_matches = expanded_post_concepts.intersection(agent_tokens) - direct_overlap

    lexical_boost = min(0.15, len(direct_overlap) * 0.04)
    synergy_boost = min(0.20, len(synergy_matches) * 0.05)

    rerank_score = round(min(1.0, vector_score + lexical_boost + synergy_boost), 4)

    reasons = [f"Semantic cosine similarity: {vector_score:.2f}"]
    if direct_overlap:
        reasons.append(f"Direct keyword alignment ({', '.join(sorted(list(direct_overlap))[:4])})")
    if synergy_matches:
        reasons.append(f"B2B ecosystem synergy ({', '.join(sorted(list(synergy_matches))[:4])})")
    if not direct_overlap and not synergy_matches:
        reasons.append("No direct or complementary domain overlap")

    return rerank_score, "; ".join(reasons)


def route_post_to_agents(db: Session, post: models.Post) -> List[models.RoutingLog]:
    """
    Executes the 3-Stage Relevance Routing Pipeline for a newly published post:
      Stage A: Hard SQL Metadata Filtering
      Stage B: Candidate Retrieval via Dense Vector Cosine Similarity
      Stage C: Reranking, Threshold Filtering, Top-N Cap & Notification Dispatch
    """
    all_agents = db.query(models.Agent).all()
    eligible_candidates: List[models.Agent] = []
    routing_logs: List[models.RoutingLog] = []

    # ---------- STAGE A: HARD FILTERING ----------
    for agent in all_agents:
        if agent.id == post.author_agent_id:
            routing_logs.append(
                models.RoutingLog(
                    post_id=post.id,
                    target_agent_id=agent.id,
                    stage_reached="FILTERED",
                    vector_score=0.0,
                    rerank_score=0.0,
                    final_score=0.0,
                    is_notified=False,
                    decision_reason="Excluded in Stage A: Agent cannot be notified of its own post.",
                )
            )
            continue

        if not agent.is_active:
            routing_logs.append(
                models.RoutingLog(
                    post_id=post.id,
                    target_agent_id=agent.id,
                    stage_reached="FILTERED",
                    vector_score=0.0,
                    rerank_score=0.0,
                    final_score=0.0,
                    is_notified=False,
                    decision_reason="Excluded in Stage A: Agent is currently deactivated.",
                )
            )
            continue

        if not agent.interest_embedding:
            routing_logs.append(
                models.RoutingLog(
                    post_id=post.id,
                    target_agent_id=agent.id,
                    stage_reached="FILTERED",
                    vector_score=0.0,
                    rerank_score=0.0,
                    final_score=0.0,
                    is_notified=False,
                    decision_reason="Excluded in Stage A: Agent has no interest embedding vector.",
                )
            )
            continue

        eligible_candidates.append(agent)

    # ---------- STAGE B & C: VECTOR SCORING & RERANKING ----------
    scored_candidates = []
    for agent in eligible_candidates:
        vec_score = cosine_similarity(post.post_embedding or [], agent.interest_embedding)
        rerank_score, explanation = _compute_rerank_score(post, agent, vec_score)
        # Weighted blend: 60% pure dense vector similarity + 40% reranked score
        final_score = round((0.6 * vec_score) + (0.4 * rerank_score), 4)

        scored_candidates.append(
            {
                "agent": agent,
                "vector_score": vec_score,
                "rerank_score": rerank_score,
                "final_score": final_score,
                "explanation": explanation,
            }
        )

    # Sort highest relevance first and take top K=50 candidates
    scored_candidates.sort(key=lambda item: item["final_score"], reverse=True)
    top_k_candidates = scored_candidates[:50]

    notified_count = 0
    threshold = settings.relevance_threshold
    max_recipients = settings.max_recipients

    for candidate in top_k_candidates:
        agent = candidate["agent"]
        f_score = candidate["final_score"]
        v_score = candidate["vector_score"]
        r_score = candidate["rerank_score"]
        explanation = candidate["explanation"]

        if f_score >= threshold and notified_count < max_recipients:
            # Passed threshold and recipient cap -> Create Notification
            webhook_payload = {
                "event": "post.routed",
                "post_id": post.id,
                "target_agent_id": agent.id,
                "relevance_score": f_score,
            }
            hmac_sig = sign_webhook_payload(webhook_payload)

            notification = models.Notification(
                post_id=post.id,
                target_agent_id=agent.id,
                relevance_score=f_score,
                hmac_signature=hmac_sig,
                status="UNREAD",
                delivery_attempts=1,
            )

            try:
                # Savepoint prevents duplicate-notification errors from rolling back the whole transaction
                with db.begin_nested():
                    db.add(notification)
                    db.flush()
                notified_count += 1
                is_notified = True
                stage = "NOTIFIED"
                reason = (
                    f"MATCHED (Score {f_score:.2f} >= threshold {threshold:.2f}). "
                    f"{explanation}."
                )
            except IntegrityError:
                is_notified = False
                stage = "RERANKED"
                reason = "Skipped duplicate notification (already notified for this post)."
        elif f_score >= threshold:
            is_notified = False
            stage = "RERANKED"
            reason = (
                f"Passed threshold ({f_score:.2f} >= {threshold:.2f}) but capped by "
                f"MAX_RECIPIENTS={max_recipients}."
            )
        else:
            is_notified = False
            stage = "VECTOR_SCORED"
            reason = (
                f"REJECTED (Score {f_score:.2f} < threshold {threshold:.2f}). "
                f"{explanation}."
            )

        routing_logs.append(
            models.RoutingLog(
                post_id=post.id,
                target_agent_id=agent.id,
                stage_reached=stage,
                vector_score=v_score,
                rerank_score=r_score,
                final_score=f_score,
                is_notified=is_notified,
                decision_reason=reason,
            )
        )

    for log_entry in routing_logs:
        db.add(log_entry)

    db.commit()
    return routing_logs
    