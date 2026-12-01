
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.modules.audit.schemas import AuditLogRead, PaginatedAuditLogs
from app.modules.audit.service import list_audit_logs
from app.modules.auth.dependencies import OrgContext, require_org_role
from app.security.rbac import ADMIN_ROLES

router = APIRouter(prefix="/audit-logs", tags=["audit"])


@router.get("", response_model=PaginatedAuditLogs)
def get_audit_logs(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    action: str | None = Query(None),
    ctx: OrgContext = Depends(require_org_role(ADMIN_ROLES)),
    db: Session = Depends(get_db),
) -> PaginatedAuditLogs:
    rows, total = list_audit_logs(
        db,
        organization_id=ctx.organization_id,
        page=page,
        page_size=page_size,
        action=action,
    )
    return PaginatedAuditLogs(
        items=[
            AuditLogRead(
                id=r.id,
                organization_id=r.organization_id,
                actor_user_id=r.actor_user_id,
                action=r.action,
                resource_type=r.resource_type,
                resource_id=r.resource_id,
                ip_address=r.ip_address,
                metadata=r.metadata_json,
                created_at=r.created_at,
            )
            for r in rows
        ],
        total=total,
        page=page,
        page_size=page_size,
    )
