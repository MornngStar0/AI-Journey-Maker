from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.identity import AuditLog


def record_audit_log(
    db: Session,
    *,
    organization_id: UUID,
    actor_user_id: UUID | None,
    action: str,
    resource_type: str,
    resource_id: str | None = None,
    ip_address: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> AuditLog:
    entry = AuditLog(
        organization_id=organization_id,
        actor_user_id=actor_user_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        ip_address=ip_address,
        metadata_json=metadata or {},
    )
    db.add(entry)
    return entry


def list_audit_logs(
    db: Session,
    *,
    organization_id: UUID,
    page: int = 1,
    page_size: int = 20,
    action: str | None = None,
) -> tuple[list[AuditLog], int]:
    stmt = select(AuditLog).where(AuditLog.organization_id == organization_id)
    count_stmt = select(func.count()).select_from(AuditLog).where(AuditLog.organization_id == organization_id)
    if action:
        stmt = stmt.where(AuditLog.action == action)
        count_stmt = count_stmt.where(AuditLog.action == action)
    total = db.execute(count_stmt).scalar_one()
    items = (
        db.execute(stmt.order_by(AuditLog.created_at.desc()).offset((page - 1) * page_size).limit(page_size))
        .scalars()
        .all()
    )
    return list(items), total
