from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field


class ProjectCreate(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    base_url: str | None = Field(default=None, max_length=512)


class ProjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=200)
    description: str | None = Field(default=None, max_length=2000)
    status: str | None = Field(default=None, pattern="^(active|archived)$")


class EnvironmentCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    env_type: str = Field(default="qa", pattern="^(development|qa|staging|production)$")
    base_url: str | None = Field(default=None, max_length=512)
    metadata: dict[str, Any] = Field(default_factory=dict)


class EnvironmentUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    env_type: str | None = Field(default=None, pattern="^(development|qa|staging|production)$")
    base_url: str | None = Field(default=None, max_length=512)
    metadata: dict[str, Any] | None = None


class EnvironmentRead(BaseModel):
    id: UUID
    organization_id: UUID
    project_id: UUID
    name: str
    env_type: str
    base_url: str | None
    metadata: dict[str, Any]
    created_at: datetime


class ProjectRead(BaseModel):
    id: UUID
    organization_id: UUID
    name: str
    slug: str
    description: str | None
    status: str
    created_by: UUID
    created_at: datetime
    updated_at: datetime
    environments: list[EnvironmentRead] = []


class PaginatedProjects(BaseModel):
    items: list[ProjectRead]
    total: int
    page: int
    page_size: int
