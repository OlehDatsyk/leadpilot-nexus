"""
LeadPilot Nexus - Workflow automation engine.

A Workflow is stored as an ordered list of steps in `Workflow.definition`:

    {"steps": [
        {"type": "trigger", "name": "lead_created", "params": {}},
        {"type": "ai_action", "name": "analyze_lead", "params": {}},
        {"type": "ai_action", "name": "score_lead", "params": {}},
        {"type": "condition", "name": "score_check",
         "params": {"field": "score", "operator": ">=", "value": 70}},
        {"type": "ai_action", "name": "generate_outreach", "params": {"channel": "Email"}},
        {"type": "data_action", "name": "create_task", "params": {"title": "Follow up"}},
        {"type": "data_action", "name": "save_result", "params": {}},
    ]}

Execution rules:
    - "trigger" steps are informational only (they describe when the
      workflow *would* fire automatically) and are skipped during manual
      execution.
    - "condition" steps stop the workflow (without failing it) if the
      condition evaluates to False, but everything already done is kept.
    - "ai_action" / "data_action" steps call into automation.actions and
      their results are appended to the run log.

The engine never raises for expected failures (missing AI key, provider
down, etc.) -- those are captured in the run result so the UI can show
exactly what happened.
"""
from __future__ import annotations

import datetime
from typing import Any, Optional

from sqlalchemy.orm import Session

import crud
import models
from automation.actions import get_action
from automation.conditions import evaluate_condition
from logging_config import get_logger

logger = get_logger("automation.engine")


def _build_context(lead: Optional[models.Lead]) -> dict[str, Any]:
    if lead is None:
        return {}
    inactive_days = 0
    reference = lead.last_contacted_at or lead.created_at
    if reference:
        inactive_days = (datetime.datetime.utcnow() - reference).days
    return {
        "lead_id": lead.id,
        "score": lead.score,
        "status": lead.status,
        "priority": lead.priority,
        "classification": lead.classification,
        "source": lead.source,
        "company": lead.company,
        "inactive_days": inactive_days,
    }


def run_workflow(
    db: Session,
    workflow: models.Workflow,
    lead: Optional[models.Lead],
    provider: str = "auto",
) -> models.WorkflowRun:
    run = crud.create_workflow_run(db, workflow.id, lead.id if lead else None)
    logger.info("Starting workflow run id=%s workflow=%s lead=%s", run.id, workflow.name,
                lead.id if lead else None)

    context = _build_context(lead)
    steps = (workflow.definition or {}).get("steps", [])
    log: list[dict[str, Any]] = []
    overall_success = True
    stopped_on_condition = False

    if not steps:
        log.append({"step": "engine", "message": "Workflow has no steps configured."})
        overall_success = False

    for step in steps:
        step_type = step.get("type")
        step_name = step.get("name")
        params = step.get("params", {}) or {}

        if step_type == "trigger":
            log.append({"step": "trigger", "name": step_name, "status": "info"})
            continue

        if step_type == "condition":
            passed = evaluate_condition(params, context)
            log.append({
                "step": "condition",
                "name": step_name,
                "params": params,
                "passed": passed,
            })
            if not passed:
                stopped_on_condition = True
                break
            continue

        if step_type in ("ai_action", "data_action"):
            if lead is None:
                log.append({
                    "step": step_type,
                    "name": step_name,
                    "status": "skipped",
                    "reason": "No lead associated with this workflow run.",
                })
                continue

            handler = get_action(step_type, step_name)
            if handler is None:
                log.append({
                    "step": step_type,
                    "name": step_name,
                    "status": "skipped",
                    "reason": f"Unknown action '{step_name}'.",
                })
                continue

            try:
                result = handler(db, lead, params, context, provider)
                result["step"] = step_type
                if not result.get("success", True):
                    overall_success = False
                log.append(result)
            except Exception as exc:  # noqa: BLE001
                logger.exception("Workflow step failed: %s/%s", step_type, step_name)
                log.append({
                    "step": step_type,
                    "name": step_name,
                    "success": False,
                    "error": str(exc),
                })
                overall_success = False
            continue

        log.append({"step": "unknown", "raw": step})

    status = models.WorkflowRunStatus.COMPLETED.value if overall_success else models.WorkflowRunStatus.FAILED.value
    result_payload = {
        "log": log,
        "stopped_on_condition": stopped_on_condition,
        "final_context": context,
    }
    finished = crud.finish_workflow_run(db, run, status, result_payload)
    logger.info("Finished workflow run id=%s status=%s", finished.id, status)
    return finished
