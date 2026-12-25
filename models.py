"""
LeadPilot Nexus - SQLAlchemy ORM models.
"""
from __future__ import annotations

import datetime
import enum

from sqlalchemy import (
    JSON,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database import Base


def utcnow() -> datetime.datetime:
    """Current UTC time as a naive datetime, matching the stored columns."""
    return datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)


class LeadStatus(str, enum.Enum):
    NEW = "New"
    CONTACTED = "Contacted"
    ENGAGED = "Engaged"
    QUALIFIED = "Qualified"
    PROPOSAL = "Proposal"
    WON = "Won"
    LOST = "Lost"
    INACTIVE = "Inactive"


class LeadPriority(str, enum.Enum):
    LOW = "Low"
    MEDIUM = "Medium"
    HIGH = "High"


class LeadClassification(str, enum.Enum):
    COLD = "Cold"
    WARM = "Warm"
    HOT = "Hot"


class InteractionType(str, enum.Enum):
    EMAIL = "Email"
    PHONE = "Phone"
    MEETING = "Meeting"
    LINKEDIN = "LinkedIn"
    NOTE = "Note"
    OTHER = "Other"


class TaskType(str, enum.Enum):
    FOLLOW_UP = "Follow-up"
    CALL = "Call"
    EMAIL = "Email"
    RESEARCH = "Research"
    MEETING = "Meeting"
    OTHER = "Other"


class TaskStatus(str, enum.Enum):
    PENDING = "Pending"
    IN_PROGRESS = "In Progress"
    COMPLETED = "Completed"


class WorkflowRunStatus(str, enum.Enum):
    RUNNING = "Running"
    COMPLETED = "Completed"
    FAILED = "Failed"


class Lead(Base):
    __tablename__ = "leads"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    first_name: Mapped[str] = mapped_column(String(120), nullable=False)
    last_name: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    email: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    phone: Mapped[str] = mapped_column(String(60), default="", nullable=False)
    job_title: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    company: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    industry: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    company_size: Mapped[str] = mapped_column(String(60), default="", nullable=False)
    location: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    website: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    source: Mapped[str] = mapped_column(String(80), default="Manual", nullable=False)

    status: Mapped[str] = mapped_column(
        Enum(LeadStatus, native_enum=False, length=20),
        default=LeadStatus.NEW.value,
        nullable=False,
    )
    priority: Mapped[str] = mapped_column(
        Enum(LeadPriority, native_enum=False, length=20),
        default=LeadPriority.MEDIUM.value,
        nullable=False,
    )
    classification: Mapped[str] = mapped_column(
        Enum(LeadClassification, native_enum=False, length=20),
        default=LeadClassification.COLD.value,
        nullable=False,
    )
    score: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    tags: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)

    created_at: Mapped[datetime.datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime.datetime] = mapped_column(
        DateTime, default=utcnow, onupdate=utcnow
    )
    last_contacted_at: Mapped[datetime.datetime | None] = mapped_column(
        DateTime, nullable=True
    )

    interactions: Mapped[list["Interaction"]] = relationship(
        "Interaction", back_populates="lead", cascade="all, delete-orphan"
    )
    analyses: Mapped[list["AIAnalysis"]] = relationship(
        "AIAnalysis", back_populates="lead", cascade="all, delete-orphan"
    )
    tasks: Mapped[list["Task"]] = relationship(
        "Task", back_populates="lead", cascade="all, delete-orphan"
    )
    workflow_runs: Mapped[list["WorkflowRun"]] = relationship(
        "WorkflowRun", back_populates="lead", cascade="all, delete-orphan"
    )

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}".strip()


class Interaction(Base):
    __tablename__ = "interactions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    lead_id: Mapped[int] = mapped_column(ForeignKey("leads.id"), nullable=False)
    interaction_type: Mapped[str] = mapped_column(
        Enum(InteractionType, native_enum=False, length=20),
        default=InteractionType.NOTE.value,
        nullable=False,
    )
    content: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime, default=utcnow)

    lead: Mapped["Lead"] = relationship("Lead", back_populates="interactions")


class AIAnalysis(Base):
    __tablename__ = "ai_analyses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    lead_id: Mapped[int] = mapped_column(ForeignKey("leads.id"), nullable=False)
    provider: Mapped[str] = mapped_column(String(40), default="", nullable=False)
    analysis_type: Mapped[str] = mapped_column(String(40), default="", nullable=False)
    result: Mapped[str] = mapped_column(Text, default="", nullable=False)  # JSON text
    score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime, default=utcnow)

    lead: Mapped["Lead"] = relationship("Lead", back_populates="analyses")


class Workflow(Base):
    __tablename__ = "workflows"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    trigger_type: Mapped[str] = mapped_column(String(60), default="manual", nullable=False)
    definition: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    enabled: Mapped[bool] = mapped_column(Integer, default=1, nullable=False)
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime, default=utcnow)

    runs: Mapped[list["WorkflowRun"]] = relationship(
        "WorkflowRun", back_populates="workflow", cascade="all, delete-orphan"
    )


class WorkflowRun(Base):
    __tablename__ = "workflow_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    workflow_id: Mapped[int] = mapped_column(ForeignKey("workflows.id"), nullable=False)
    lead_id: Mapped[int | None] = mapped_column(ForeignKey("leads.id"), nullable=True)
    status: Mapped[str] = mapped_column(
        Enum(WorkflowRunStatus, native_enum=False, length=20),
        default=WorkflowRunStatus.RUNNING.value,
        nullable=False,
    )
    result: Mapped[dict] = mapped_column(JSON, default=dict, nullable=False)
    started_at: Mapped[datetime.datetime] = mapped_column(DateTime, default=utcnow)
    completed_at: Mapped[datetime.datetime | None] = mapped_column(DateTime, nullable=True)

    workflow: Mapped["Workflow"] = relationship("Workflow", back_populates="runs")
    lead: Mapped["Lead"] = relationship("Lead", back_populates="workflow_runs")


class Task(Base):
    __tablename__ = "tasks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    lead_id: Mapped[int | None] = mapped_column(ForeignKey("leads.id"), nullable=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    task_type: Mapped[str] = mapped_column(
        Enum(TaskType, native_enum=False, length=20),
        default=TaskType.OTHER.value,
        nullable=False,
    )
    due_date: Mapped[datetime.datetime | None] = mapped_column(DateTime, nullable=True)
    status: Mapped[str] = mapped_column(
        Enum(TaskStatus, native_enum=False, length=20),
        default=TaskStatus.PENDING.value,
        nullable=False,
    )
    created_at: Mapped[datetime.datetime] = mapped_column(DateTime, default=utcnow)

    lead: Mapped["Lead"] = relationship("Lead", back_populates="tasks")
