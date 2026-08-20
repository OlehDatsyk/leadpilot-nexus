"""
LeadPilot Nexus - AI service layer.

This module is the bridge between the database models and the AI router.
Every AI-powered feature (analysis, scoring, outreach, follow-up,
summary, next action, classification) has a `run_*` function here that:

    1. Builds the lead + interaction context.
    2. Calls the AI router (with automatic failover).
    3. Persists an AIAnalysis record either way (success or failure) so
       the lead's AI history page always reflects what was attempted.
    4. Applies side effects to the Lead row where appropriate (e.g.
       scoring updates lead.score / lead.classification).
"""
from __future__ import annotations

import datetime
from dataclasses import dataclass, field
from typing import Any, Optional

from sqlalchemy.orm import Session

import crud
import models
from ai import prompts
from ai.router import ai_router
from logging_config import get_logger

logger = get_logger("services.ai_service")


@dataclass
class AIFeatureResult:
    success: bool
    provider_used: Optional[str] = None
    data: dict[str, Any] = field(default_factory=dict)
    attempts: list[dict[str, Any]] = field(default_factory=list)
    error: Optional[str] = None
    analysis_id: Optional[int] = None


def _lead_dict(lead: models.Lead) -> dict[str, Any]:
    return {
        "full_name": lead.full_name,
        "first_name": lead.first_name,
        "last_name": lead.last_name,
        "job_title": lead.job_title,
        "company": lead.company,
        "industry": lead.industry,
        "company_size": lead.company_size,
        "location": lead.location,
        "website": lead.website,
        "source": lead.source,
        "status": lead.status,
        "priority": lead.priority,
        "tags": lead.tags,
        "notes": lead.notes,
    }


def _interactions_list(db: Session, lead_id: int) -> list[dict[str, Any]]:
    interactions = crud.list_interactions(db, lead_id=lead_id, limit=15)
    return [
        {
            "interaction_type": i.interaction_type,
            "content": i.content,
            "created_at": i.created_at.isoformat(),
        }
        for i in interactions
    ]


def _persist(
    db: Session,
    lead: models.Lead,
    analysis_type: str,
    run_result,
    score: Optional[int] = None,
) -> AIFeatureResult:
    if run_result.success:
        analysis = crud.create_ai_analysis(
            db,
            lead_id=lead.id,
            provider=run_result.provider_used or "unknown",
            analysis_type=analysis_type,
            result=run_result.data,
            score=score,
        )
        return AIFeatureResult(
            success=True,
            provider_used=run_result.provider_used,
            data=run_result.data,
            attempts=run_result.attempts,
            analysis_id=analysis.id,
        )

    analysis = crud.create_ai_analysis(
        db,
        lead_id=lead.id,
        provider="none",
        analysis_type=analysis_type,
        result={"error": run_result.error, "attempts": run_result.attempts},
        score=None,
    )
    return AIFeatureResult(
        success=False,
        attempts=run_result.attempts,
        error=run_result.error,
        analysis_id=analysis.id,
    )


def run_lead_analysis(db: Session, lead: models.Lead, provider: str = "auto") -> AIFeatureResult:
    system, user = prompts.lead_analysis_prompt(_lead_dict(lead), _interactions_list(db, lead.id))
    result = ai_router.run(system, user, preferred=provider)
    return _persist(db, lead, "full_analysis", result)


def run_lead_scoring(db: Session, lead: models.Lead, provider: str = "auto") -> AIFeatureResult:
    system, user = prompts.lead_scoring_prompt(_lead_dict(lead), _interactions_list(db, lead.id))
    result = ai_router.run(system, user, preferred=provider)

    if result.success:
        score = result.data.get("score")
        classification = result.data.get("classification")
        try:
            score = int(score)
        except (TypeError, ValueError):
            score = None
        if score is not None:
            score = max(0, min(100, score))
            lead.score = score
            if not classification:
                classification = "Hot" if score >= 70 else "Warm" if score >= 40 else "Cold"
        if classification in {"Cold", "Warm", "Hot"}:
            lead.classification = classification
        lead.updated_at = datetime.datetime.utcnow()
        db.commit()

    return _persist(db, lead, "score", result, score=lead.score if result.success else None)


def run_outreach_generation(
    db: Session,
    lead: models.Lead,
    provider: str = "auto",
    channel: str = "Email",
    tone: str = "Professional",
    length: str = "Medium",
) -> AIFeatureResult:
    system, user = prompts.outreach_prompt(_lead_dict(lead), channel, tone, length)
    result = ai_router.run(system, user, preferred=provider)
    return _persist(db, lead, f"outreach_{channel.lower().replace(' ', '_')}", result)


def run_followup_generation(
    db: Session,
    lead: models.Lead,
    provider: str = "auto",
    previous_message: str = "",
    previous_response: str = "",
    tone: str = "Professional",
    length: str = "Medium",
) -> AIFeatureResult:
    reference = lead.last_contacted_at or lead.created_at
    days_since = (datetime.datetime.utcnow() - reference).days if reference else 0

    if not previous_message:
        analyses = crud.list_ai_analyses(db, lead.id)
        for a in analyses:
            if a.analysis_type.startswith("outreach"):
                import json

                try:
                    previous_message = json.loads(a.result).get("message", "")
                except Exception:  # noqa: BLE001
                    pass
                break

    system, user = prompts.followup_prompt(
        _lead_dict(lead), previous_message, previous_response, days_since, tone, length
    )
    result = ai_router.run(system, user, preferred=provider)
    return _persist(db, lead, "followup", result)


def run_lead_summary(db: Session, lead: models.Lead, provider: str = "auto") -> AIFeatureResult:
    system, user = prompts.summary_prompt(_lead_dict(lead), _interactions_list(db, lead.id))
    result = ai_router.run(system, user, preferred=provider)
    return _persist(db, lead, "summary", result)


def run_next_action(db: Session, lead: models.Lead, provider: str = "auto") -> AIFeatureResult:
    system, user = prompts.next_action_prompt(_lead_dict(lead), _interactions_list(db, lead.id))
    result = ai_router.run(system, user, preferred=provider)
    return _persist(db, lead, "next_action", result)


def run_lead_classification(db: Session, lead: models.Lead, provider: str = "auto") -> AIFeatureResult:
    system, user = prompts.classification_prompt(_lead_dict(lead), _interactions_list(db, lead.id))
    result = ai_router.run(system, user, preferred=provider)

    if result.success:
        stage = result.data.get("stage")
        if stage in prompts.CLASSIFICATION_STAGES:
            lead.status = stage
            lead.updated_at = datetime.datetime.utcnow()
            db.commit()

    return _persist(db, lead, "classification", result)
