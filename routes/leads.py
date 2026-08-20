"""LeadPilot Nexus - Lead REST endpoints."""
from __future__ import annotations

import io

from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

import crud
import schemas
from database import get_db
from services.csv_service import export_leads_to_csv, import_leads_from_csv
from services.lead_service import create_lead_and_trigger_workflow

router = APIRouter(prefix="/api/leads", tags=["leads"])


@router.get("", response_model=dict)
def list_leads(
    search: str = "",
    status: str = "",
    priority: str = "",
    classification: str = "",
    source: str = "",
    sort_by: str = "created_at",
    sort_dir: str = "desc",
    page: int = 1,
    page_size: int = 25,
    db: Session = Depends(get_db),
):
    leads, total = crud.list_leads(
        db,
        search=search,
        status=status,
        priority=priority,
        classification=classification,
        source=source,
        sort_by=sort_by,
        sort_dir=sort_dir,
        page=page,
        page_size=page_size,
    )
    return {
        "items": [schemas.LeadOut.model_validate(l).model_dump() for l in leads],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.post("", response_model=schemas.LeadOut)
def create_lead(payload: schemas.LeadCreate, db: Session = Depends(get_db)):
    lead = create_lead_and_trigger_workflow(db, payload)
    return schemas.LeadOut.model_validate(lead)


@router.get("/export")
def export_leads(db: Session = Depends(get_db)):
    csv_text = export_leads_to_csv(db)
    return StreamingResponse(
        io.BytesIO(csv_text.encode("utf-8")),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=leadpilot_leads_export.csv"},
    )


@router.post("/import", response_model=schemas.CSVImportResult)
async def import_leads(file: UploadFile = File(...), db: Session = Depends(get_db)):
    if not file.filename or not file.filename.lower().endswith(".csv"):
        raise HTTPException(status_code=400, detail="Please upload a .csv file.")
    content = await file.read()
    result = import_leads_from_csv(db, io.BytesIO(content))
    return result


@router.get("/{lead_id}", response_model=schemas.LeadOut)
def get_lead(lead_id: int, db: Session = Depends(get_db)):
    lead = crud.get_lead(db, lead_id)
    if lead is None:
        raise HTTPException(status_code=404, detail="Lead not found.")
    return schemas.LeadOut.model_validate(lead)


@router.put("/{lead_id}", response_model=schemas.LeadOut)
def update_lead(lead_id: int, payload: schemas.LeadUpdate, db: Session = Depends(get_db)):
    lead = crud.get_lead(db, lead_id)
    if lead is None:
        raise HTTPException(status_code=404, detail="Lead not found.")
    lead = crud.update_lead(db, lead, payload)
    return schemas.LeadOut.model_validate(lead)


@router.delete("/{lead_id}")
def delete_lead(lead_id: int, db: Session = Depends(get_db)):
    lead = crud.get_lead(db, lead_id)
    if lead is None:
        raise HTTPException(status_code=404, detail="Lead not found.")
    crud.delete_lead(db, lead)
    return {"success": True}


@router.get("/{lead_id}/interactions", response_model=list[schemas.InteractionOut])
def get_lead_interactions(lead_id: int, db: Session = Depends(get_db)):
    lead = crud.get_lead(db, lead_id)
    if lead is None:
        raise HTTPException(status_code=404, detail="Lead not found.")
    return crud.list_interactions(db, lead_id=lead_id)


@router.get("/{lead_id}/tasks", response_model=list[schemas.TaskOut])
def get_lead_tasks(lead_id: int, db: Session = Depends(get_db)):
    lead = crud.get_lead(db, lead_id)
    if lead is None:
        raise HTTPException(status_code=404, detail="Lead not found.")
    return crud.list_tasks(db, lead_id=lead_id)


@router.get("/{lead_id}/analyses", response_model=list[schemas.AIAnalysisOut])
def get_lead_analyses(lead_id: int, db: Session = Depends(get_db)):
    lead = crud.get_lead(db, lead_id)
    if lead is None:
        raise HTTPException(status_code=404, detail="Lead not found.")
    return crud.list_ai_analyses(db, lead_id)


@router.get("/{lead_id}/workflow-runs", response_model=list[schemas.WorkflowRunOut])
def get_lead_workflow_runs(lead_id: int, db: Session = Depends(get_db)):
    lead = crud.get_lead(db, lead_id)
    if lead is None:
        raise HTTPException(status_code=404, detail="Lead not found.")
    runs = [r for r in crud.list_workflow_runs(db, limit=10_000) if r.lead_id == lead_id]
    return runs
