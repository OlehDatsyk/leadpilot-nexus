"""LeadPilot Nexus - Lead-related business logic that sits above crud.py."""
from __future__ import annotations

from typing import Optional

from sqlalchemy.orm import Session

import crud
import models
import schemas


def create_lead_and_trigger_workflow(
    db: Session, data: schemas.LeadCreate, run_new_lead_workflow: bool = True
) -> models.Lead:
    lead = crud.create_lead(db, data)

    if run_new_lead_workflow:
        from services.workflow_service import trigger_workflows_for_event

        # Fire-and-continue: automation failures must never block lead
        # creation from succeeding.
        try:
            trigger_workflows_for_event(db, "lead_created", lead)
        except Exception:  # noqa: BLE001
            pass

    return lead


def get_lead_or_none(db: Session, lead_id: int) -> Optional[models.Lead]:
    return crud.get_lead(db, lead_id)
