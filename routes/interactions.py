"""LeadPilot Nexus - Interaction REST endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

import crud
import schemas
from database import get_db

router = APIRouter(prefix="/api/interactions", tags=["interactions"])


@router.get("", response_model=list[schemas.InteractionOut])
def list_interactions(lead_id: int | None = None, db: Session = Depends(get_db)):
    return crud.list_interactions(db, lead_id=lead_id)


@router.post("", response_model=schemas.InteractionOut)
def create_interaction(payload: schemas.InteractionCreate, db: Session = Depends(get_db)):
    lead = crud.get_lead(db, payload.lead_id)
    if lead is None:
        raise HTTPException(status_code=404, detail="Lead not found.")
    return crud.create_interaction(db, payload)
