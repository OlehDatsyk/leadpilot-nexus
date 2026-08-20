"""LeadPilot Nexus - Workflow orchestration service."""
from __future__ import annotations

from typing import Optional

from sqlalchemy.orm import Session

import crud
import models
import schemas
from automation.engine import run_workflow
from automation.workflows import DEFAULT_WORKFLOWS
from logging_config import get_logger

logger = get_logger("services.workflow_service")


def seed_default_workflows(db: Session) -> None:
    """Create the built-in demo workflows once, on first startup."""
    existing_names = {w.name for w in crud.list_workflows(db)}
    for template in DEFAULT_WORKFLOWS:
        if template["name"] in existing_names:
            continue
        steps = [schemas.WorkflowStep(**step) for step in template["steps"]]
        crud.create_workflow(
            db,
            schemas.WorkflowCreate(
                name=template["name"],
                description=template["description"],
                trigger_type=template["trigger_type"],
                enabled=template["enabled"],
                steps=steps,
            ),
        )
        logger.info("Seeded default workflow: %s", template["name"])


def trigger_workflows_for_event(
    db: Session, event: str, lead: Optional[models.Lead], provider: str = "auto"
) -> list[models.WorkflowRun]:
    """Run every enabled workflow whose trigger_type matches this event."""
    workflows = [
        w for w in crud.list_workflows(db) if w.enabled and w.trigger_type == event
    ]
    runs = []
    for workflow in workflows:
        runs.append(run_workflow(db, workflow, lead, provider=provider))
    return runs


def run_workflow_now(
    db: Session, workflow: models.Workflow, lead_id: Optional[int], provider: str = "auto"
) -> models.WorkflowRun:
    lead = crud.get_lead(db, lead_id) if lead_id else None
    return run_workflow(db, workflow, lead, provider=provider)


def serialize_workflow(db: Session, workflow: models.Workflow) -> dict:
    stats = crud.workflow_stats(db, workflow.id)
    return {
        "id": workflow.id,
        "name": workflow.name,
        "description": workflow.description,
        "trigger_type": workflow.trigger_type,
        "enabled": bool(workflow.enabled),
        "created_at": workflow.created_at,
        "steps": (workflow.definition or {}).get("steps", []),
        **stats,
    }
