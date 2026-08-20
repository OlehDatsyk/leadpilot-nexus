"""
LeadPilot Nexus - Pydantic schemas for API request/response validation.
"""
from __future__ import annotations

import datetime
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


# ---------------------------------------------------------------------------
# Lead
# ---------------------------------------------------------------------------
class LeadBase(BaseModel):
    first_name: str = Field(..., min_length=1, max_length=120)
    last_name: str = Field("", max_length=120)
    email: str = Field("", max_length=255)
    phone: str = Field("", max_length=60)
    job_title: str = Field("", max_length=160)
    company: str = Field("", max_length=200)
    industry: str = Field("", max_length=120)
    company_size: str = Field("", max_length=60)
    location: str = Field("", max_length=160)
    website: str = Field("", max_length=255)
    source: str = Field("Manual", max_length=80)
    status: str = Field("New", max_length=20)
    priority: str = Field("Medium", max_length=20)
    tags: str = Field("", max_length=500)
    notes: str = Field("", max_length=8000)

    @field_validator("email")
    @classmethod
    def validate_email(cls, v: str) -> str:
        v = (v or "").strip()
        if v and "@" not in v:
            raise ValueError("Invalid email address")
        return v


class LeadCreate(LeadBase):
    pass


class LeadUpdate(BaseModel):
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    job_title: Optional[str] = None
    company: Optional[str] = None
    industry: Optional[str] = None
    company_size: Optional[str] = None
    location: Optional[str] = None
    website: Optional[str] = None
    source: Optional[str] = None
    status: Optional[str] = None
    priority: Optional[str] = None
    classification: Optional[str] = None
    score: Optional[int] = None
    tags: Optional[str] = None
    notes: Optional[str] = None


class LeadOut(LeadBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    classification: str
    score: int
    created_at: datetime.datetime
    updated_at: datetime.datetime
    last_contacted_at: Optional[datetime.datetime] = None
    full_name: str = ""


# ---------------------------------------------------------------------------
# Interaction
# ---------------------------------------------------------------------------
class InteractionCreate(BaseModel):
    lead_id: int
    interaction_type: str = Field("Note", max_length=20)
    content: str = Field("", max_length=8000)


class InteractionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    lead_id: int
    interaction_type: str
    content: str
    created_at: datetime.datetime


# ---------------------------------------------------------------------------
# AI Analysis
# ---------------------------------------------------------------------------
class AIAnalysisOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    lead_id: int
    provider: str
    analysis_type: str
    result: str
    score: Optional[int] = None
    created_at: datetime.datetime


class AIRequest(BaseModel):
    provider: str = Field("auto", description="auto | openai | anthropic | gemini | groq")
    tone: str = Field("Professional", description="Professional | Friendly | Concise | Persuasive")
    length: str = Field("Medium", description="Short | Medium | Long")
    channel: str = Field(
        "Email",
        description="Email | LinkedIn message | Short follow-up | Sales introduction | Product pitch",
    )
    previous_message: str = Field("", max_length=8000)
    previous_response: str = Field("", max_length=8000)


class AIResultOut(BaseModel):
    success: bool
    provider_used: Optional[str] = None
    analysis_type: str
    result: dict[str, Any] | str
    attempts: list[dict[str, Any]] = Field(default_factory=list)
    error: Optional[str] = None


# ---------------------------------------------------------------------------
# Task
# ---------------------------------------------------------------------------
class TaskCreateSchema(BaseModel):
    lead_id: Optional[int] = None
    title: str = Field(..., min_length=1, max_length=200)
    description: str = Field("", max_length=4000)
    task_type: str = Field("Other", max_length=20)
    due_date: Optional[datetime.datetime] = None
    status: str = Field("Pending", max_length=20)


class TaskUpdateSchema(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    task_type: Optional[str] = None
    due_date: Optional[datetime.datetime] = None
    status: Optional[str] = None


class TaskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    lead_id: Optional[int] = None
    title: str
    description: str
    task_type: str
    due_date: Optional[datetime.datetime] = None
    status: str
    created_at: datetime.datetime


# ---------------------------------------------------------------------------
# Workflow
# ---------------------------------------------------------------------------
class WorkflowStep(BaseModel):
    type: str  # trigger | condition | ai_action | data_action
    name: str
    params: dict[str, Any] = Field(default_factory=dict)


class WorkflowCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=160)
    description: str = Field("", max_length=2000)
    trigger_type: str = Field("manual", max_length=60)
    enabled: bool = True
    steps: list[WorkflowStep] = Field(default_factory=list)


class WorkflowUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    trigger_type: Optional[str] = None
    enabled: Optional[bool] = None
    steps: Optional[list[WorkflowStep]] = None


class WorkflowOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str
    trigger_type: str
    enabled: bool
    created_at: datetime.datetime
    steps: list[dict[str, Any]] = Field(default_factory=list)
    run_count: int = 0
    success_rate: float = 0.0
    last_run_at: Optional[datetime.datetime] = None
    last_status: Optional[str] = None


class WorkflowRunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    workflow_id: int
    lead_id: Optional[int] = None
    status: str
    result: dict[str, Any]
    started_at: datetime.datetime
    completed_at: Optional[datetime.datetime] = None


class WorkflowRunRequest(BaseModel):
    lead_id: Optional[int] = None


# ---------------------------------------------------------------------------
# Dashboard / providers
# ---------------------------------------------------------------------------
class ProviderStatus(BaseModel):
    name: str
    display_name: str
    configured: bool
    model: str


class ProvidersOut(BaseModel):
    providers: list[ProviderStatus]
    priority_order: list[str]
    primary: Optional[str] = None


class DashboardStats(BaseModel):
    total_leads: int
    hot_leads: int
    warm_leads: int
    cold_leads: int
    new_leads: int
    qualified_leads: int
    won_leads: int
    lost_leads: int
    pending_tasks: int
    active_workflows: int
    status_distribution: dict[str, int]
    score_distribution: dict[str, int]
    source_distribution: dict[str, int]
    recent_activity: list[dict[str, Any]]


class CSVImportResult(BaseModel):
    imported: int
    skipped: int
    errors: list[str]
