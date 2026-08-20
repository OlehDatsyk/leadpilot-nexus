"""LeadPilot Nexus - AI REST endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

import crud
import schemas
from ai.router import ai_router
from database import get_db
from services import ai_service

router = APIRouter(prefix="/api", tags=["ai"])


def _to_result_schema(analysis_type: str, feature_result: ai_service.AIFeatureResult) -> schemas.AIResultOut:
    return schemas.AIResultOut(
        success=feature_result.success,
        provider_used=feature_result.provider_used,
        analysis_type=analysis_type,
        result=feature_result.data if feature_result.success else {},
        attempts=feature_result.attempts,
        error=feature_result.error,
    )


def _get_lead_or_404(db: Session, lead_id: int):
    lead = crud.get_lead(db, lead_id)
    if lead is None:
        raise HTTPException(status_code=404, detail="Lead not found.")
    return lead


@router.get("/ai/providers", response_model=schemas.ProvidersOut)
def get_providers():
    statuses = ai_router.status()
    return schemas.ProvidersOut(
        providers=[schemas.ProviderStatus(**s) for s in statuses],
        priority_order=ai_router.priority,
        primary=ai_router.priority[0] if ai_router.priority else None,
    )


@router.post("/leads/{lead_id}/analyse", response_model=schemas.AIResultOut)
@router.post("/leads/{lead_id}/analyze", response_model=schemas.AIResultOut)
def analyse_lead(lead_id: int, payload: schemas.AIRequest, db: Session = Depends(get_db)):
    lead = _get_lead_or_404(db, lead_id)
    result = ai_service.run_lead_analysis(db, lead, provider=payload.provider)
    return _to_result_schema("full_analysis", result)


@router.post("/leads/{lead_id}/score", response_model=schemas.AIResultOut)
def score_lead(lead_id: int, payload: schemas.AIRequest, db: Session = Depends(get_db)):
    lead = _get_lead_or_404(db, lead_id)
    result = ai_service.run_lead_scoring(db, lead, provider=payload.provider)
    return _to_result_schema("score", result)


@router.post("/leads/{lead_id}/outreach", response_model=schemas.AIResultOut)
def generate_outreach(lead_id: int, payload: schemas.AIRequest, db: Session = Depends(get_db)):
    lead = _get_lead_or_404(db, lead_id)
    result = ai_service.run_outreach_generation(
        db,
        lead,
        provider=payload.provider,
        channel=payload.channel,
        tone=payload.tone,
        length=payload.length,
    )
    return _to_result_schema("outreach", result)


@router.post("/leads/{lead_id}/followup", response_model=schemas.AIResultOut)
def generate_followup(lead_id: int, payload: schemas.AIRequest, db: Session = Depends(get_db)):
    lead = _get_lead_or_404(db, lead_id)
    result = ai_service.run_followup_generation(
        db,
        lead,
        provider=payload.provider,
        previous_message=payload.previous_message,
        previous_response=payload.previous_response,
        tone=payload.tone,
        length=payload.length,
    )
    return _to_result_schema("followup", result)


@router.post("/leads/{lead_id}/summary", response_model=schemas.AIResultOut)
def summarize_lead(lead_id: int, payload: schemas.AIRequest, db: Session = Depends(get_db)):
    lead = _get_lead_or_404(db, lead_id)
    result = ai_service.run_lead_summary(db, lead, provider=payload.provider)
    return _to_result_schema("summary", result)


@router.post("/leads/{lead_id}/next-action", response_model=schemas.AIResultOut)
def next_action(lead_id: int, payload: schemas.AIRequest, db: Session = Depends(get_db)):
    lead = _get_lead_or_404(db, lead_id)
    result = ai_service.run_next_action(db, lead, provider=payload.provider)
    return _to_result_schema("next_action", result)


@router.post("/leads/{lead_id}/classify", response_model=schemas.AIResultOut)
def classify_lead(lead_id: int, payload: schemas.AIRequest, db: Session = Depends(get_db)):
    lead = _get_lead_or_404(db, lead_id)
    result = ai_service.run_lead_classification(db, lead, provider=payload.provider)
    return _to_result_schema("classification", result)
