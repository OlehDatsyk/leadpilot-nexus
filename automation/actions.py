"""
LeadPilot Nexus - Workflow action executors.

Two kinds of actions:
    - AI actions: call into services.ai_service to run a real AI feature
      against the lead (analysis, scoring, outreach, follow-up, etc.)
    - Data actions: mutate the database directly (change status/priority,
      create a task, save a note, ...)

Each action function takes (db, lead, params, context, ai_provider) and
returns a small JSON-serializable result dict that gets stored on the
WorkflowRun record.
"""
from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

import crud
import models
from logging_config import get_logger

logger = get_logger("automation.actions")


def action_ai_analyze(db: Session, lead: models.Lead, params: dict, context: dict, provider: str) -> dict:
    from services.ai_service import run_lead_analysis

    result = run_lead_analysis(db, lead, provider=provider)
    if result.success:
        context["last_analysis"] = result.data
    return {"action": "ai_analyze", "success": result.success, "provider_used": result.provider_used,
            "error": result.error}


def action_ai_score(db: Session, lead: models.Lead, params: dict, context: dict, provider: str) -> dict:
    from services.ai_service import run_lead_scoring

    result = run_lead_scoring(db, lead, provider=provider)
    if result.success:
        context["score"] = lead.score
        context["classification"] = lead.classification
    return {"action": "ai_score", "success": result.success, "provider_used": result.provider_used,
            "score": lead.score, "error": result.error}


def action_ai_classify(db: Session, lead: models.Lead, params: dict, context: dict, provider: str) -> dict:
    from services.ai_service import run_lead_classification

    result = run_lead_classification(db, lead, provider=provider)
    if result.success:
        context["status"] = lead.status
    return {"action": "ai_classify", "success": result.success, "provider_used": result.provider_used,
            "status": lead.status, "error": result.error}


def action_ai_outreach(db: Session, lead: models.Lead, params: dict, context: dict, provider: str) -> dict:
    from services.ai_service import run_outreach_generation

    result = run_outreach_generation(
        db,
        lead,
        provider=provider,
        channel=params.get("channel", "Email"),
        tone=params.get("tone", "Professional"),
        length=params.get("length", "Medium"),
    )
    if result.success:
        context["last_outreach"] = result.data
    return {"action": "ai_outreach", "success": result.success, "provider_used": result.provider_used,
            "error": result.error}


def action_ai_followup(db: Session, lead: models.Lead, params: dict, context: dict, provider: str) -> dict:
    from services.ai_service import run_followup_generation

    result = run_followup_generation(db, lead, provider=provider)
    if result.success:
        context["last_followup"] = result.data
    return {"action": "ai_followup", "success": result.success, "provider_used": result.provider_used,
            "error": result.error}


def action_set_priority(db: Session, lead: models.Lead, params: dict, context: dict, provider: str) -> dict:
    value = params.get("value", "Medium")
    lead.priority = value
    db.commit()
    context["priority"] = value
    return {"action": "set_priority", "success": True, "value": value}


def action_set_status(db: Session, lead: models.Lead, params: dict, context: dict, provider: str) -> dict:
    value = params.get("value", lead.status)
    lead.status = value
    db.commit()
    context["status"] = value
    return {"action": "set_status", "success": True, "value": value}


def action_create_task(db: Session, lead: models.Lead, params: dict, context: dict, provider: str) -> dict:
    import schemas

    title = params.get("title") or "Follow up with lead"
    description = params.get("description", "")
    task_type = params.get("task_type", "Follow-up")
    task = crud.create_task(
        db,
        schemas.TaskCreateSchema(
            lead_id=lead.id,
            title=title,
            description=description,
            task_type=task_type,
        ),
    )
    return {"action": "create_task", "success": True, "task_id": task.id, "title": title}


def action_save_result(db: Session, lead: models.Lead, params: dict, context: dict, provider: str) -> dict:
    """No-op 'save' step used purely to mark a workflow's final result stage."""
    return {"action": "save_result", "success": True, "snapshot": {
        "score": context.get("score"),
        "classification": context.get("classification"),
        "status": context.get("status"),
        "priority": context.get("priority"),
    }}


AI_ACTIONS = {
    "analyze_lead": action_ai_analyze,
    "analyse_lead": action_ai_analyze,
    "score_lead": action_ai_score,
    "classify_lead": action_ai_classify,
    "generate_outreach": action_ai_outreach,
    "generate_followup": action_ai_followup,
}

DATA_ACTIONS = {
    "set_priority": action_set_priority,
    "set_status": action_set_status,
    "create_task": action_create_task,
    "save_result": action_save_result,
}


def get_action(action_type: str, name: str):
    if action_type == "ai_action":
        return AI_ACTIONS.get(name)
    if action_type == "data_action":
        return DATA_ACTIONS.get(name)
    return None
