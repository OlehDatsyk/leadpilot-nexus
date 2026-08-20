"""LeadPilot Nexus - Workflow REST endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

import crud
import schemas
from database import get_db
from services.workflow_service import run_workflow_now, serialize_workflow

router = APIRouter(prefix="/api/workflows", tags=["workflows"])


@router.get("", response_model=list[schemas.WorkflowOut])
def list_workflows(db: Session = Depends(get_db)):
    workflows = crud.list_workflows(db)
    return [serialize_workflow(db, w) for w in workflows]


@router.post("", response_model=schemas.WorkflowOut)
def create_workflow(payload: schemas.WorkflowCreate, db: Session = Depends(get_db)):
    workflow = crud.create_workflow(db, payload)
    return serialize_workflow(db, workflow)


@router.get("/{workflow_id}", response_model=schemas.WorkflowOut)
def get_workflow(workflow_id: int, db: Session = Depends(get_db)):
    workflow = crud.get_workflow(db, workflow_id)
    if workflow is None:
        raise HTTPException(status_code=404, detail="Workflow not found.")
    return serialize_workflow(db, workflow)


@router.put("/{workflow_id}", response_model=schemas.WorkflowOut)
def update_workflow(workflow_id: int, payload: schemas.WorkflowUpdate, db: Session = Depends(get_db)):
    workflow = crud.get_workflow(db, workflow_id)
    if workflow is None:
        raise HTTPException(status_code=404, detail="Workflow not found.")
    workflow = crud.update_workflow(db, workflow, payload)
    return serialize_workflow(db, workflow)


@router.delete("/{workflow_id}")
def delete_workflow(workflow_id: int, db: Session = Depends(get_db)):
    workflow = crud.get_workflow(db, workflow_id)
    if workflow is None:
        raise HTTPException(status_code=404, detail="Workflow not found.")
    crud.delete_workflow(db, workflow)
    return {"success": True}


@router.post("/{workflow_id}/run", response_model=schemas.WorkflowRunOut)
def run_workflow_endpoint(
    workflow_id: int, payload: schemas.WorkflowRunRequest, db: Session = Depends(get_db)
):
    workflow = crud.get_workflow(db, workflow_id)
    if workflow is None:
        raise HTTPException(status_code=404, detail="Workflow not found.")
    if payload.lead_id is not None and crud.get_lead(db, payload.lead_id) is None:
        raise HTTPException(status_code=404, detail="Lead not found.")
    run = run_workflow_now(db, workflow, payload.lead_id)
    return run


@router.get("/{workflow_id}/runs", response_model=list[schemas.WorkflowRunOut])
def list_runs(workflow_id: int, db: Session = Depends(get_db)):
    workflow = crud.get_workflow(db, workflow_id)
    if workflow is None:
        raise HTTPException(status_code=404, detail="Workflow not found.")
    return crud.list_workflow_runs(db, workflow_id=workflow_id)
