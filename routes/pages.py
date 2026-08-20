"""LeadPilot Nexus - HTML page routes (server-rendered via Jinja2)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

import crud
from config import settings
from database import get_db

router = APIRouter(tags=["pages"])
templates = Jinja2Templates(directory="templates")


def _base_ctx() -> dict:
    return {"app_name": settings.app_name, "author": settings.author}


@router.get("/")
def dashboard_page(request: Request):
    return templates.TemplateResponse(request, "dashboard.html", _base_ctx())


@router.get("/leads")
def leads_page(request: Request):
    return templates.TemplateResponse(request, "leads.html", _base_ctx())


@router.get("/leads/{lead_id}")
def lead_detail_page(request: Request, lead_id: int, db: Session = Depends(get_db)):
    ctx = _base_ctx()
    ctx["lead_id"] = lead_id
    return templates.TemplateResponse(request, "lead_detail.html", ctx)


@router.get("/ai")
def ai_page(request: Request):
    return templates.TemplateResponse(request, "ai.html", _base_ctx())


@router.get("/workflows")
def workflows_page(request: Request):
    return templates.TemplateResponse(request, "workflows.html", _base_ctx())


@router.get("/tasks")
def tasks_page(request: Request):
    return templates.TemplateResponse(request, "tasks.html", _base_ctx())


@router.get("/interactions")
def interactions_page(request: Request):
    return templates.TemplateResponse(request, "interactions.html", _base_ctx())


@router.get("/providers")
def providers_page(request: Request):
    return templates.TemplateResponse(request, "providers.html", _base_ctx())


@router.get("/settings")
def settings_page(request: Request):
    return templates.TemplateResponse(request, "settings.html", _base_ctx())
