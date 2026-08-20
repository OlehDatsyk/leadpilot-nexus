"""
LeadPilot Nexus - Database CRUD operations.

Keeping this logic out of app.py / routes keeps the route handlers thin
and makes the data-access layer easy to test in isolation.
"""
from __future__ import annotations

import datetime
import json
from typing import Optional

from sqlalchemy import func, or_
from sqlalchemy.orm import Session

import models
import schemas

# ---------------------------------------------------------------------------
# Leads
# ---------------------------------------------------------------------------
def create_lead(db: Session, data: schemas.LeadCreate) -> models.Lead:
    lead = models.Lead(**data.model_dump())
    db.add(lead)
    db.commit()
    db.refresh(lead)
    return lead


def get_lead(db: Session, lead_id: int) -> Optional[models.Lead]:
    return db.get(models.Lead, lead_id)


def list_leads(
    db: Session,
    search: str = "",
    status: str = "",
    priority: str = "",
    classification: str = "",
    source: str = "",
    sort_by: str = "created_at",
    sort_dir: str = "desc",
    page: int = 1,
    page_size: int = 25,
) -> tuple[list[models.Lead], int]:
    query = db.query(models.Lead)

    if search:
        like = f"%{search}%"
        query = query.filter(
            or_(
                models.Lead.first_name.ilike(like),
                models.Lead.last_name.ilike(like),
                models.Lead.email.ilike(like),
                models.Lead.company.ilike(like),
                models.Lead.job_title.ilike(like),
                models.Lead.tags.ilike(like),
            )
        )
    if status:
        query = query.filter(models.Lead.status == status)
    if priority:
        query = query.filter(models.Lead.priority == priority)
    if classification:
        query = query.filter(models.Lead.classification == classification)
    if source:
        query = query.filter(models.Lead.source == source)

    total = query.count()

    sort_column = getattr(models.Lead, sort_by, models.Lead.created_at)
    if sort_dir == "asc":
        query = query.order_by(sort_column.asc())
    else:
        query = query.order_by(sort_column.desc())

    page = max(page, 1)
    page_size = max(min(page_size, 200), 1)
    leads = query.offset((page - 1) * page_size).limit(page_size).all()
    return leads, total


def update_lead(db: Session, lead: models.Lead, data: schemas.LeadUpdate) -> models.Lead:
    updates = data.model_dump(exclude_unset=True)
    for key, value in updates.items():
        setattr(lead, key, value)
    lead.updated_at = datetime.datetime.utcnow()
    db.commit()
    db.refresh(lead)
    return lead


def delete_lead(db: Session, lead: models.Lead) -> None:
    db.delete(lead)
    db.commit()


def touch_last_contacted(db: Session, lead: models.Lead) -> None:
    lead.last_contacted_at = datetime.datetime.utcnow()
    db.commit()


# ---------------------------------------------------------------------------
# Interactions
# ---------------------------------------------------------------------------
def create_interaction(db: Session, data: schemas.InteractionCreate) -> models.Interaction:
    interaction = models.Interaction(**data.model_dump())
    db.add(interaction)
    lead = db.get(models.Lead, data.lead_id)
    if lead is not None:
        lead.last_contacted_at = datetime.datetime.utcnow()
    db.commit()
    db.refresh(interaction)
    return interaction


def list_interactions(
    db: Session, lead_id: Optional[int] = None, limit: int = 200
) -> list[models.Interaction]:
    query = db.query(models.Interaction)
    if lead_id is not None:
        query = query.filter(models.Interaction.lead_id == lead_id)
    return query.order_by(models.Interaction.created_at.desc()).limit(limit).all()


# ---------------------------------------------------------------------------
# AI Analyses
# ---------------------------------------------------------------------------
def create_ai_analysis(
    db: Session,
    lead_id: int,
    provider: str,
    analysis_type: str,
    result: dict,
    score: Optional[int] = None,
) -> models.AIAnalysis:
    analysis = models.AIAnalysis(
        lead_id=lead_id,
        provider=provider,
        analysis_type=analysis_type,
        result=json.dumps(result, ensure_ascii=False),
        score=score,
    )
    db.add(analysis)
    db.commit()
    db.refresh(analysis)
    return analysis


def list_ai_analyses(db: Session, lead_id: int) -> list[models.AIAnalysis]:
    return (
        db.query(models.AIAnalysis)
        .filter(models.AIAnalysis.lead_id == lead_id)
        .order_by(models.AIAnalysis.created_at.desc())
        .all()
    )


# ---------------------------------------------------------------------------
# Tasks
# ---------------------------------------------------------------------------
def create_task(db: Session, data: schemas.TaskCreateSchema) -> models.Task:
    task = models.Task(**data.model_dump())
    db.add(task)
    db.commit()
    db.refresh(task)
    return task


def get_task(db: Session, task_id: int) -> Optional[models.Task]:
    return db.get(models.Task, task_id)


def list_tasks(
    db: Session, status: str = "", lead_id: Optional[int] = None
) -> list[models.Task]:
    query = db.query(models.Task)
    if status:
        query = query.filter(models.Task.status == status)
    if lead_id is not None:
        query = query.filter(models.Task.lead_id == lead_id)
    return query.order_by(models.Task.created_at.desc()).all()


def update_task(db: Session, task: models.Task, data: schemas.TaskUpdateSchema) -> models.Task:
    updates = data.model_dump(exclude_unset=True)
    for key, value in updates.items():
        setattr(task, key, value)
    db.commit()
    db.refresh(task)
    return task


# ---------------------------------------------------------------------------
# Workflows
# ---------------------------------------------------------------------------
def create_workflow(db: Session, data: schemas.WorkflowCreate) -> models.Workflow:
    workflow = models.Workflow(
        name=data.name,
        description=data.description,
        trigger_type=data.trigger_type,
        enabled=data.enabled,
        definition={"steps": [step.model_dump() for step in data.steps]},
    )
    db.add(workflow)
    db.commit()
    db.refresh(workflow)
    return workflow


def get_workflow(db: Session, workflow_id: int) -> Optional[models.Workflow]:
    return db.get(models.Workflow, workflow_id)


def list_workflows(db: Session) -> list[models.Workflow]:
    return db.query(models.Workflow).order_by(models.Workflow.created_at.desc()).all()


def update_workflow(
    db: Session, workflow: models.Workflow, data: schemas.WorkflowUpdate
) -> models.Workflow:
    updates = data.model_dump(exclude_unset=True)
    if "steps" in updates:
        steps = updates.pop("steps")
        workflow.definition = {"steps": steps}
    for key, value in updates.items():
        setattr(workflow, key, value)
    db.commit()
    db.refresh(workflow)
    return workflow


def delete_workflow(db: Session, workflow: models.Workflow) -> None:
    db.delete(workflow)
    db.commit()


def create_workflow_run(
    db: Session, workflow_id: int, lead_id: Optional[int]
) -> models.WorkflowRun:
    run = models.WorkflowRun(
        workflow_id=workflow_id,
        lead_id=lead_id,
        status=models.WorkflowRunStatus.RUNNING.value,
        result={},
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    return run


def finish_workflow_run(
    db: Session, run: models.WorkflowRun, status: str, result: dict
) -> models.WorkflowRun:
    run.status = status
    run.result = result
    run.completed_at = datetime.datetime.utcnow()
    db.commit()
    db.refresh(run)
    return run


def list_workflow_runs(
    db: Session, workflow_id: Optional[int] = None, limit: int = 100
) -> list[models.WorkflowRun]:
    query = db.query(models.WorkflowRun)
    if workflow_id is not None:
        query = query.filter(models.WorkflowRun.workflow_id == workflow_id)
    return query.order_by(models.WorkflowRun.started_at.desc()).limit(limit).all()


def workflow_stats(db: Session, workflow_id: int) -> dict:
    runs = list_workflow_runs(db, workflow_id=workflow_id, limit=10_000)
    total = len(runs)
    completed = sum(1 for r in runs if r.status == models.WorkflowRunStatus.COMPLETED.value)
    success_rate = round((completed / total) * 100, 1) if total else 0.0
    last_run = runs[0] if runs else None
    return {
        "run_count": total,
        "success_rate": success_rate,
        "last_run_at": last_run.started_at if last_run else None,
        "last_status": last_run.status if last_run else None,
    }


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------
def dashboard_stats(db: Session) -> dict:
    total_leads = db.query(func.count(models.Lead.id)).scalar() or 0

    def count_where(**kwargs):
        query = db.query(func.count(models.Lead.id))
        for key, value in kwargs.items():
            query = query.filter(getattr(models.Lead, key) == value)
        return query.scalar() or 0

    hot = count_where(classification=models.LeadClassification.HOT.value)
    warm = count_where(classification=models.LeadClassification.WARM.value)
    cold = count_where(classification=models.LeadClassification.COLD.value)
    new = count_where(status=models.LeadStatus.NEW.value)
    qualified = count_where(status=models.LeadStatus.QUALIFIED.value)
    won = count_where(status=models.LeadStatus.WON.value)
    lost = count_where(status=models.LeadStatus.LOST.value)

    pending_tasks = (
        db.query(func.count(models.Task.id))
        .filter(models.Task.status != models.TaskStatus.COMPLETED.value)
        .scalar()
        or 0
    )
    active_workflows = (
        db.query(func.count(models.Workflow.id))
        .filter(models.Workflow.enabled == True)  # noqa: E712
        .scalar()
        or 0
    )

    status_rows = (
        db.query(models.Lead.status, func.count(models.Lead.id))
        .group_by(models.Lead.status)
        .all()
    )
    status_distribution = {row[0]: row[1] for row in status_rows}

    source_rows = (
        db.query(models.Lead.source, func.count(models.Lead.id))
        .group_by(models.Lead.source)
        .all()
    )
    source_distribution = {row[0] or "Unknown": row[1] for row in source_rows}

    score_buckets = {"0-39": 0, "40-69": 0, "70-100": 0}
    for (score,) in db.query(models.Lead.score).all():
        if score is None:
            continue
        if score < 40:
            score_buckets["0-39"] += 1
        elif score < 70:
            score_buckets["40-69"] += 1
        else:
            score_buckets["70-100"] += 1

    recent_interactions = (
        db.query(models.Interaction)
        .order_by(models.Interaction.created_at.desc())
        .limit(10)
        .all()
    )
    recent_activity = [
        {
            "type": "interaction",
            "lead_id": i.lead_id,
            "description": f"{i.interaction_type} logged",
            "timestamp": i.created_at.isoformat(),
        }
        for i in recent_interactions
    ]

    return {
        "total_leads": total_leads,
        "hot_leads": hot,
        "warm_leads": warm,
        "cold_leads": cold,
        "new_leads": new,
        "qualified_leads": qualified,
        "won_leads": won,
        "lost_leads": lost,
        "pending_tasks": pending_tasks,
        "active_workflows": active_workflows,
        "status_distribution": status_distribution,
        "score_distribution": score_buckets,
        "source_distribution": source_distribution,
        "recent_activity": recent_activity,
    }
