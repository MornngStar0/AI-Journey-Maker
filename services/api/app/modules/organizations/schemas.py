from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, EmailStr, Field


class OrganizationCreate(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    plan_tier: str = Field(default="starter", max_length=50)


class OrganizationUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=200)
    settings: dict[str, Any] | None = None


class OrganizationRead(BaseModel):
    id: UUID
    name: str
    slug: str
    plan_tier: str
    settings: dict[str, Any]
    created_at: datetime
    updated_at: datetime


class MemberRead(BaseModel):
    id: UUID
    user_id: UUID
    email: EmailStr
    full_name: str
    role: str
    status: str
    created_at: datetime


class MemberUpdate(BaseModel):
    role: str | None = None
    status: str | None = None


class InvitationCreate(BaseModel):
    email: EmailStr
    role: str = Field(default="tester")


class InvitationRead(BaseModel):
    id: UUID
    organization_id: UUID
    email: EmailStr
    role: str
    expires_at: datetime
    accepted_at: datetime | None
    created_at: datetime
    invitation_token: str | None = None


class InvitationAcceptRequest(BaseModel):
    token: str = Field(min_length=16, max_length=256)


class RetentionPolicyRead(BaseModel):
    organization_id: UUID
    media_retention_days: int
    derived_retention_days: int
    audit_retention_days: int
    auto_purge_enabled: bool
    updated_at: datetime


class RetentionPolicyUpdate(BaseModel):
    media_retention_days: int | None = Field(default=None, ge=1, le=3650)
    derived_retention_days: int | None = Field(default=None, ge=1, le=3650)
    audit_retention_days: int | None = Field(default=None, ge=30, le=3650)
    auto_purge_enabled: bool | None = None
