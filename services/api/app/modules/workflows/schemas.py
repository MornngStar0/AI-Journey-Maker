from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field


class WorkflowCreate(BaseModel):
    project_id: UUID
    environment_id: UUID | None = None
    source_session_id: UUID | None = None
    name: str = Field(min_length=2, max_length=255)
    module: str = Field(default="General", max_length=200)
    summary: str = Field(default="", max_length=4000)


class StepCreate(BaseModel):
    step_key: str = Field(min_length=2, max_length=64)
    sequence_number: int = Field(ge=1)
    node_type: Literal["start", "action", "decision", "system_result", "end", "unknown"] = "action"
    title: str = Field(min_length=1, max_length=255)
    actor: str | None = Field(default=None, max_length=128)
    module: str | None = Field(default=None, max_length=128)
    action: str = Field(min_length=1, max_length=2000)
    observed_result: str | None = Field(default=None, max_length=2000)
    expected_result: str | None = Field(default=None, max_length=2000)
    preconditions: list[str] = Field(default_factory=list)
    postconditions: list[str] = Field(default_factory=list)
    business_rules: list[str] = Field(default_factory=list)
    branch_conditions: list[str] = Field(default_factory=list)
    unknowns: list[str] = Field(default_factory=list)
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    review_status: Literal["needs_review", "approved", "flagged", "uncertain"] = "needs_review"
    position_x: float = 120.0
    position_y: float = 120.0


class StepUpdate(BaseModel):
    sequence_number: int | None = Field(default=None, ge=1)
    node_type: Literal["start", "action", "decision", "system_result", "end", "unknown"] | None = None
    title: str | None = Field(default=None, min_length=1, max_length=255)
    actor: str | None = Field(default=None, max_length=128)
    module: str | None = Field(default=None, max_length=128)
    action: str | None = Field(default=None, min_length=1, max_length=2000)
    observed_result: str | None = None
    expected_result: str | None = None
    preconditions: list[str] | None = None
    postconditions: list[str] | None = None
    business_rules: list[str] | None = None
    branch_conditions: list[str] | None = None
    unknowns: list[str] | None = None
    review_status: Literal["needs_review", "approved", "flagged", "uncertain"] | None = None
    position_x: float | None = None
    position_y: float | None = None


class EdgeCreate(BaseModel):
    source_step_id: UUID
    target_step_id: UUID
    edge_type: Literal["next", "conditional", "alternative", "exception", "failure"] = "next"
    label: str | None = Field(default=None, max_length=200)
    condition_expression: str | None = Field(default=None, max_length=512)


class EvidenceCreate(BaseModel):
    evidence_type: Literal[
        "transcript_segment",
        "screenshot",
        "web_event",
        "desktop_event",
        "android_event",
        "ios_event",
        "media_timestamp",
        "manual_annotation",
    ]
    target_id: str | None = Field(default=None, max_length=128)
    media_timestamp_ms: int | None = Field(default=None, ge=0)
    excerpt: str | None = Field(default=None, max_length=2000)


class EvidenceRead(BaseModel):
    id: UUID
    step_id: UUID
    evidence_type: str
    target_id: str | None
    media_timestamp_ms: int | None
    excerpt: str | None
    confidence: float
    created_at: datetime


class StepRead(BaseModel):
    id: UUID
    version_id: UUID
    step_key: str
    sequence_number: int
    node_type: str
    title: str
    actor: str | None
    module: str | None
    action: str
    observed_result: str | None
    expected_result: str | None
    preconditions: list[str]
    postconditions: list[str]
    business_rules: list[str]
    branch_conditions: list[str]
    unknowns: list[str]
    confidence: float
    review_status: str
    position_x: float
    position_y: float
    evidence_links: list[EvidenceRead] = []


class EdgeRead(BaseModel):
    id: UUID
    version_id: UUID
    source_step_id: UUID
    target_step_id: UUID
    edge_type: str
    label: str | None
    condition_expression: str | None


class ReviewDecisionRequest(BaseModel):
    notes: str | None = Field(default=None, max_length=2000)


class CommentCreate(BaseModel):
    step_id: UUID | None = None
    body: str = Field(min_length=1, max_length=2000)


class CommentRead(BaseModel):
    id: UUID
    version_id: UUID
    step_id: UUID | None
    author_id: UUID
    body: str
    resolved: bool
    created_at: datetime


class ReviewRecordRead(BaseModel):
    id: UUID
    version_id: UUID
    reviewer_id: UUID
    decision: str
    summary_notes: str | None
    created_at: datetime


class WorkflowVersionUpdate(BaseModel):
    steps: list[StepCreate] | None = None
    edges: list[dict[str, Any]] | None = None


class WorkflowVersionRead(BaseModel):
    id: UUID
    organization_id: UUID
    workflow_id: UUID
    version_number: int
    schema_version: str
    status: str
    is_immutable: bool
    ai_metadata: dict[str, Any]
    validation_report: dict[str, Any]
    created_by: UUID
    approved_by: UUID | None
    approved_at: datetime | None
    created_at: datetime
    updated_at: datetime
    steps: list[StepRead] = []
    edges: list[EdgeRead] = []
    reviews: list[ReviewRecordRead] = []
    comments: list[CommentRead] = []


class WorkflowRead(BaseModel):
    id: UUID
    organization_id: UUID
    project_id: UUID
    environment_id: UUID | None
    source_session_id: UUID | None
    name: str
    module: str
    summary: str
    status: str
    current_version_id: UUID | None
    created_at: datetime
    updated_at: datetime
    versions: list[dict[str, Any]] = []
