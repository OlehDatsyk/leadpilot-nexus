"""LeadPilot Nexus - Task REST endpoints."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

import crud
import schemas
from database import get_db

router = APIRouter(prefix="/api/tasks", tags=["tasks"])


@router.get("", response_model=list[schemas.TaskOut])
def list_tasks(status: str = "", lead_id: int | None = None, db: Session = Depends(get_db)):
    return crud.list_tasks(db, status=status, lead_id=lead_id)


@router.post("", response_model=schemas.TaskOut)
def create_task(payload: schemas.TaskCreateSchema, db: Session = Depends(get_db)):
    return crud.create_task(db, payload)


@router.put("/{task_id}", response_model=schemas.TaskOut)
def update_task(task_id: int, payload: schemas.TaskUpdateSchema, db: Session = Depends(get_db)):
    task = crud.get_task(db, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found.")
    return crud.update_task(db, task, payload)
