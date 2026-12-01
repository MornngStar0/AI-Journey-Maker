from collections.abc import Callable
from dataclasses import dataclass
from uuid import UUID

import jwt
from fastapi import Cookie, Depends, Header, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db, set_rls_org_context
from app.core.exceptions import AppError
from app.models.identity import Membership, User
from app.security.crypto import decode_access_token


@dataclass
class OrgContext:
    user: User
    organization_id: UUID
    role: str
    ip_address: str | None


def get_current_user(
    request: Request,
    authorization: str | None = Header(default=None),
    ajm_access_token: str | None = Cookie(default=None),
    db: Session = Depends(get_db),
) -> User:
    token: str | None = None
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization.split(" ", 1)[1].strip()
    elif ajm_access_token:
        token = ajm_access_token

    if not token:
        raise AppError("UNAUTHORIZED", "Authentication credentials were not provided.", status.HTTP_401_UNAUTHORIZED)

    try:
        payload = decode_access_token(token)
        user_id = UUID(str(payload["sub"]))
    except (jwt.InvalidTokenError, KeyError, ValueError):
        raise AppError("INVALID_TOKEN", "Access token is invalid or expired.", status.HTTP_401_UNAUTHORIZED)

    user = db.execute(select(User).where(User.id == user_id)).scalar_one_or_none()
    if not user or not user.is_active:
        raise AppError("UNAUTHORIZED", "User account is inactive or missing.", status.HTTP_401_UNAUTHORIZED)
    return user


def get_org_context(
    request: Request,
    x_organization_id: str | None = Header(default=None, alias="X-Organization-Id"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrgContext:
    org_id_str = x_organization_id or request.path_params.get("org_id")
    if not org_id_str:
        # Fallback to user's sole active membership if exactly one exists
        set_rls_org_context(db, None, bypass=True)
        memberships = (
            db.execute(
                select(Membership).where(Membership.user_id == user.id, Membership.status == "active")
            )
            .scalars()
            .all()
        )
        if len(memberships) == 1:
            m = memberships[0]
            set_rls_org_context(db, m.organization_id, bypass=False)
            client_ip = request.client.host if request.client else None
            return OrgContext(user=user, organization_id=m.organization_id, role=m.role, ip_address=client_ip)
        raise AppError(
            "ORGANIZATION_REQUIRED",
            "X-Organization-Id header is required for multi-organization accounts.",
            status.HTTP_400_BAD_REQUEST,
        )

    try:
        org_id = UUID(org_id_str)
    except ValueError:
        raise AppError("INVALID_ORGANIZATION_ID", "Invalid organization UUID.", status.HTTP_400_BAD_REQUEST)

    set_rls_org_context(db, org_id, bypass=False)
    membership = db.execute(
        select(Membership).where(
            Membership.organization_id == org_id,
            Membership.user_id == user.id,
            Membership.status == "active",
        )
    ).scalar_one_or_none()

    if not membership:
        raise AppError(
            "FORBIDDEN_ORGANIZATION",
            "You do not have access to this organization.",
            status.HTTP_403_FORBIDDEN,
        )

    client_ip = request.client.host if request.client else None
    return OrgContext(user=user, organization_id=org_id, role=membership.role, ip_address=client_ip)


def require_org_role(allowed_roles: set[str]) -> Callable[..., OrgContext]:
    def dependency(ctx: OrgContext = Depends(get_org_context)) -> OrgContext:
        if ctx.role not in allowed_roles:
            raise AppError(
                "INSUFFICIENT_PERMISSIONS",
                f"Role '{ctx.role}' is not permitted to perform this action.",
                status.HTTP_403_FORBIDDEN,
            )
        return ctx

    return dependency
