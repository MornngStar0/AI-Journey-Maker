from datetime import UTC, timedelta
from uuid import UUID

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db, set_rls_org_context, utcnow
from app.core.exceptions import AppError
from app.models.identity import (
    Invitation,
    Membership,
    Organization,
    RetentionPolicy,
    User,
)
from app.modules.audit.service import record_audit_log
from app.modules.auth.dependencies import OrgContext, get_current_user, require_org_role
from app.modules.auth.service import slugify
from app.modules.organizations.schemas import (
    InvitationAcceptRequest,
    InvitationCreate,
    InvitationRead,
    MemberRead,
    MemberUpdate,
    OrganizationCreate,
    OrganizationRead,
    OrganizationUpdate,
    RetentionPolicyRead,
    RetentionPolicyUpdate,
)
from app.security.crypto import generate_opaque_token, hash_token
from app.security.rbac import ADMIN_ROLES, ALL_ROLES, OrgRole

router = APIRouter(tags=["organizations"])


def _require_org_membership(db: Session, org_id: UUID, user_id: UUID, allowed_roles: set[str] | None = None) -> Membership:
    set_rls_org_context(db, org_id, bypass=False)
    membership = db.execute(
        select(Membership).where(
            Membership.organization_id == org_id,
            Membership.user_id == user_id,
            Membership.status == "active",
        )
    ).scalar_one_or_none()
    if not membership:
        raise AppError("FORBIDDEN_ORGANIZATION", "Not a member of this organization.", status.HTTP_403_FORBIDDEN)
    if allowed_roles and membership.role not in allowed_roles:
        raise AppError("INSUFFICIENT_PERMISSIONS", "Insufficient organization role.", status.HTTP_403_FORBIDDEN)
    return membership


@router.get("/organizations", response_model=list[OrganizationRead])
def list_organizations(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[OrganizationRead]:
    set_rls_org_context(db, None, bypass=True)
    orgs = (
        db.execute(
            select(Organization)
            .join(Membership, Membership.organization_id == Organization.id)
            .where(Membership.user_id == user.id, Membership.status == "active")
            .order_by(Organization.created_at.desc())
        )
        .scalars()
        .all()
    )
    return [
        OrganizationRead(
            id=o.id,
            name=o.name,
            slug=o.slug,
            plan_tier=o.plan_tier,
            settings=o.settings,
            created_at=o.created_at,
            updated_at=o.updated_at,
        )
        for o in orgs
    ]


@router.post("/organizations", response_model=OrganizationRead, status_code=status.HTTP_201_CREATED)
def create_organization(
    payload: OrganizationCreate,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrganizationRead:
    base_slug = slugify(payload.name)
    slug = base_slug
    idx = 1
    while db.execute(select(Organization).where(Organization.slug == slug)).scalar_one_or_none():
        slug = f"{base_slug}-{idx}"
        idx += 1

    org = Organization(name=payload.name.strip(), slug=slug, plan_tier=payload.plan_tier)
    db.add(org)
    db.flush()
    set_rls_org_context(db, org.id, bypass=True)
    db.add(Membership(organization_id=org.id, user_id=user.id, role=OrgRole.OWNER.value, status="active"))
    db.add(RetentionPolicy(organization_id=org.id, updated_by=user.id))
    record_audit_log(
        db,
        organization_id=org.id,
        actor_user_id=user.id,
        action="organization.created",
        resource_type="organization",
        resource_id=str(org.id),
        ip_address=request.client.host if request.client else None,
    )
    db.commit()
    db.refresh(org)
    return OrganizationRead(
        id=org.id,
        name=org.name,
        slug=org.slug,
        plan_tier=org.plan_tier,
        settings=org.settings,
        created_at=org.created_at,
        updated_at=org.updated_at,
    )


@router.get("/organizations/{org_id}", response_model=OrganizationRead)
def get_organization(
    org_id: UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrganizationRead:
    _require_org_membership(db, org_id, user.id)
    org = db.execute(select(Organization).where(Organization.id == org_id)).scalar_one_or_none()
    if not org:
        raise AppError("NOT_FOUND", "Organization not found.", status.HTTP_404_NOT_FOUND)
    return OrganizationRead(
        id=org.id,
        name=org.name,
        slug=org.slug,
        plan_tier=org.plan_tier,
        settings=org.settings,
        created_at=org.created_at,
        updated_at=org.updated_at,
    )


@router.patch("/organizations/{org_id}", response_model=OrganizationRead)
def update_organization(
    org_id: UUID,
    payload: OrganizationUpdate,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> OrganizationRead:
    _require_org_membership(db, org_id, user.id, ADMIN_ROLES)
    org = db.execute(select(Organization).where(Organization.id == org_id)).scalar_one_or_none()
    if not org:
        raise AppError("NOT_FOUND", "Organization not found.", status.HTTP_404_NOT_FOUND)
    if payload.name is not None:
        org.name = payload.name.strip()
    if payload.settings is not None:
        org.settings = {**org.settings, **payload.settings}
    record_audit_log(
        db,
        organization_id=org.id,
        actor_user_id=user.id,
        action="organization.updated",
        resource_type="organization",
        resource_id=str(org.id),
        ip_address=request.client.host if request.client else None,
    )
    db.commit()
    db.refresh(org)
    return OrganizationRead(
        id=org.id,
        name=org.name,
        slug=org.slug,
        plan_tier=org.plan_tier,
        settings=org.settings,
        created_at=org.created_at,
        updated_at=org.updated_at,
    )


@router.get("/organizations/{org_id}/members", response_model=list[MemberRead])
def list_members(
    org_id: UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[MemberRead]:
    _require_org_membership(db, org_id, user.id)
    rows = db.execute(
        select(Membership, User)
        .join(User, Membership.user_id == User.id)
        .where(Membership.organization_id == org_id)
        .order_by(Membership.created_at.asc())
    ).all()
    return [
        MemberRead(
            id=m.id,
            user_id=u.id,
            email=u.email,
            full_name=u.full_name,
            role=m.role,
            status=m.status,
            created_at=m.created_at,
        )
        for m, u in rows
    ]


@router.post("/organizations/{org_id}/invitations", response_model=InvitationRead, status_code=status.HTTP_201_CREATED)
def invite_member(
    org_id: UUID,
    payload: InvitationCreate,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> InvitationRead:
    _require_org_membership(db, org_id, user.id, ADMIN_ROLES)
    if payload.role not in ALL_ROLES:
        raise AppError("INVALID_ROLE", f"Unsupported role: {payload.role}", status.HTTP_400_BAD_REQUEST)
    if payload.role == OrgRole.OWNER.value:
        raise AppError("FORBIDDEN_ROLE", "Cannot invite directly as owner.", status.HTTP_403_FORBIDDEN)

    raw_token = generate_opaque_token(32)
    inv = Invitation(
        organization_id=org_id,
        email=payload.email.strip().lower(),
        role=payload.role,
        token_hash=hash_token(raw_token),
        invited_by=user.id,
        expires_at=utcnow() + timedelta(days=7),
    )
    db.add(inv)
    record_audit_log(
        db,
        organization_id=org_id,
        actor_user_id=user.id,
        action="member.invited",
        resource_type="invitation",
        resource_id=str(inv.id),
        ip_address=request.client.host if request.client else None,
        metadata={"email": inv.email, "role": inv.role},
    )
    db.commit()
    db.refresh(inv)
    return InvitationRead(
        id=inv.id,
        organization_id=inv.organization_id,
        email=inv.email,
        role=inv.role,
        expires_at=inv.expires_at,
        accepted_at=inv.accepted_at,
        created_at=inv.created_at,
        invitation_token=raw_token,
    )


@router.post("/invitations/accept", response_model=MemberRead)
def accept_invitation(
    payload: InvitationAcceptRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MemberRead:
    set_rls_org_context(db, None, bypass=True)
    inv = db.execute(
        select(Invitation).where(Invitation.token_hash == hash_token(payload.token))
    ).scalar_one_or_none()
    if not inv or inv.accepted_at is not None:
        raise AppError("INVALID_INVITATION", "Invitation token is invalid or already accepted.", status.HTTP_400_BAD_REQUEST)
    expires = inv.expires_at if inv.expires_at.tzinfo else inv.expires_at.replace(tzinfo=UTC)
    if expires < utcnow():
        raise AppError("INVITATION_EXPIRED", "Invitation token has expired.", status.HTTP_400_BAD_REQUEST)
    if inv.email.lower() != user.email.lower():
        raise AppError("EMAIL_MISMATCH", "Invitation was issued to a different email address.", status.HTTP_403_FORBIDDEN)

    existing = db.execute(
        select(Membership).where(Membership.organization_id == inv.organization_id, Membership.user_id == user.id)
    ).scalar_one_or_none()
    if existing:
        existing.role = inv.role
        existing.status = "active"
        member = existing
    else:
        member = Membership(
            organization_id=inv.organization_id,
            user_id=user.id,
            role=inv.role,
            status="active",
        )
        db.add(member)
    inv.accepted_at = utcnow()
    record_audit_log(
        db,
        organization_id=inv.organization_id,
        actor_user_id=user.id,
        action="member.joined",
        resource_type="membership",
        resource_id=str(member.id),
    )
    db.commit()
    db.refresh(member)
    return MemberRead(
        id=member.id,
        user_id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=member.role,
        status=member.status,
        created_at=member.created_at,
    )


@router.patch("/organizations/{org_id}/members/{member_id}", response_model=MemberRead)
def update_member(
    org_id: UUID,
    member_id: UUID,
    payload: MemberUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> MemberRead:
    actor = _require_org_membership(db, org_id, user.id, ADMIN_ROLES)
    member = db.execute(
        select(Membership).where(Membership.id == member_id, Membership.organization_id == org_id)
    ).scalar_one_or_none()
    if not member:
        raise AppError("NOT_FOUND", "Member not found.", status.HTTP_404_NOT_FOUND)
    if member.role == OrgRole.OWNER.value and actor.role != OrgRole.OWNER.value:
        raise AppError("FORBIDDEN", "Only an owner can modify another owner.", status.HTTP_403_FORBIDDEN)

    if payload.role is not None:
        if payload.role not in ALL_ROLES:
            raise AppError("INVALID_ROLE", "Unsupported role.", status.HTTP_400_BAD_REQUEST)
        member.role = payload.role
    if payload.status is not None:
        if payload.status not in {"active", "suspended"}:
            raise AppError("INVALID_STATUS", "Unsupported status.", status.HTTP_400_BAD_REQUEST)
        member.status = payload.status

    record_audit_log(
        db,
        organization_id=org_id,
        actor_user_id=user.id,
        action="member.updated",
        resource_type="membership",
        resource_id=str(member.id),
        metadata={"role": member.role, "status": member.status},
    )
    db.commit()
    target_user = db.execute(select(User).where(User.id == member.user_id)).scalar_one()
    return MemberRead(
        id=member.id,
        user_id=target_user.id,
        email=target_user.email,
        full_name=target_user.full_name,
        role=member.role,
        status=member.status,
        created_at=member.created_at,
    )


@router.get("/organizations/{org_id}/retention", response_model=RetentionPolicyRead)
def get_retention_policy(
    org_id: UUID,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> RetentionPolicyRead:
    _require_org_membership(db, org_id, user.id, ADMIN_ROLES)
    policy = db.execute(select(RetentionPolicy).where(RetentionPolicy.organization_id == org_id)).scalar_one_or_none()
    if not policy:
        policy = RetentionPolicy(organization_id=org_id, updated_by=user.id)
        db.add(policy)
        db.commit()
        db.refresh(policy)
    return RetentionPolicyRead(
        organization_id=policy.organization_id,
        media_retention_days=policy.media_retention_days,
        derived_retention_days=policy.derived_retention_days,
        audit_retention_days=policy.audit_retention_days,
        auto_purge_enabled=policy.auto_purge_enabled,
        updated_at=policy.updated_at,
    )


@router.patch("/organizations/{org_id}/retention", response_model=RetentionPolicyRead)
def update_retention_policy(
    org_id: UUID,
    payload: RetentionPolicyUpdate,
    ctx: OrgContext = Depends(require_org_role(ADMIN_ROLES)),
    db: Session = Depends(get_db),
) -> RetentionPolicyRead:
    if ctx.organization_id != org_id:
        raise AppError("FORBIDDEN", "Organization header mismatch.", status.HTTP_403_FORBIDDEN)
    policy = db.execute(select(RetentionPolicy).where(RetentionPolicy.organization_id == org_id)).scalar_one_or_none()
    if not policy:
        policy = RetentionPolicy(organization_id=org_id)
        db.add(policy)
    if payload.media_retention_days is not None:
        policy.media_retention_days = payload.media_retention_days
    if payload.derived_retention_days is not None:
        policy.derived_retention_days = payload.derived_retention_days
    if payload.audit_retention_days is not None:
        policy.audit_retention_days = payload.audit_retention_days
    if payload.auto_purge_enabled is not None:
        policy.auto_purge_enabled = payload.auto_purge_enabled
    policy.updated_by = ctx.user.id
    record_audit_log(
        db,
        organization_id=org_id,
        actor_user_id=ctx.user.id,
        action="retention_policy.updated",
        resource_type="retention_policy",
        resource_id=str(policy.id),
    )
    db.commit()
    db.refresh(policy)
    return RetentionPolicyRead(
        organization_id=policy.organization_id,
        media_retention_days=policy.media_retention_days,
        derived_retention_days=policy.derived_retention_days,
        audit_retention_days=policy.audit_retention_days,
        auto_purge_enabled=policy.auto_purge_enabled,
        updated_at=policy.updated_at,
    )
