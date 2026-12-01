import re
from datetime import UTC, timedelta
from uuid import UUID, uuid4

from fastapi import status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import set_rls_org_context, utcnow
from app.core.exceptions import AppError
from app.models.identity import (
    Membership,
    Organization,
    PasswordResetToken,
    RetentionPolicy,
    User,
    UserSession,
)
from app.modules.audit.service import record_audit_log
from app.modules.auth.schemas import MembershipSummary, UserRead
from app.security.crypto import (
    create_access_token,
    generate_opaque_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.security.rbac import OrgRole


def slugify(text_val: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", text_val.lower()).strip("-")
    return base or "org"


def build_user_read(db: Session, user: User) -> UserRead:
    set_rls_org_context(db, None, bypass=True)
    rows = db.execute(
        select(Membership, Organization)
        .join(Organization, Membership.organization_id == Organization.id)
        .where(Membership.user_id == user.id, Membership.status == "active")
    ).all()
    memberships = [
        MembershipSummary(
            organization_id=org.id,
            organization_name=org.name,
            organization_slug=org.slug,
            role=m.role,
            status=m.status,
        )
        for m, org in rows
    ]
    return UserRead(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        is_active=user.is_active,
        is_verified=user.is_verified,
        last_login_at=user.last_login_at,
        created_at=user.created_at,
        memberships=memberships,
    )


def _issue_session_tokens(
    db: Session,
    user: User,
    *,
    family_id: UUID | None = None,
    user_agent: str | None = None,
    ip_address: str | None = None,
) -> tuple[str, str]:
    settings = get_settings()
    raw_refresh = generate_opaque_token(48)
    sess = UserSession(
        user_id=user.id,
        family_id=family_id or uuid4(),
        token_hash=hash_token(raw_refresh),
        expires_at=utcnow() + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
        user_agent=user_agent[:512] if user_agent else None,
        ip_address=ip_address[:64] if ip_address else None,
    )
    db.add(sess)
    access_token = create_access_token(str(user.id), user.email)
    return access_token, raw_refresh


def register_user(
    db: Session,
    *,
    email: str,
    password: str,
    full_name: str,
    organization_name: str | None = None,
    user_agent: str | None = None,
    ip_address: str | None = None,
) -> tuple[User, str, str]:
    normalized_email = email.strip().lower()
    existing = db.execute(select(User).where(User.email == normalized_email)).scalar_one_or_none()
    if existing:
        raise AppError("EMAIL_EXISTS", "An account with this email already exists.", status.HTTP_409_CONFLICT)

    user = User(
        email=normalized_email,
        password_hash=hash_password(password),
        full_name=full_name.strip(),
        is_active=True,
        is_verified=False,
        last_login_at=utcnow(),
    )
    db.add(user)
    db.flush()

    if organization_name:
        base_slug = slugify(organization_name)
        slug = base_slug
        counter = 1
        while db.execute(select(Organization).where(Organization.slug == slug)).scalar_one_or_none():
            slug = f"{base_slug}-{counter}"
            counter += 1
        org = Organization(name=organization_name.strip(), slug=slug)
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
            ip_address=ip_address,
        )

    access_token, raw_refresh = _issue_session_tokens(
        db, user, user_agent=user_agent, ip_address=ip_address
    )
    db.commit()
    db.refresh(user)
    return user, access_token, raw_refresh


def authenticate_user(
    db: Session,
    *,
    email: str,
    password: str,
    user_agent: str | None = None,
    ip_address: str | None = None,
) -> tuple[User, str, str]:
    normalized_email = email.strip().lower()
    user = db.execute(select(User).where(User.email == normalized_email)).scalar_one_or_none()
    if not user or not verify_password(password, user.password_hash):
        raise AppError("INVALID_CREDENTIALS", "Invalid email or password.", status.HTTP_401_UNAUTHORIZED)
    if not user.is_active:
        raise AppError("ACCOUNT_DISABLED", "Account is deactivated.", status.HTTP_403_FORBIDDEN)

    user.last_login_at = utcnow()
    access_token, raw_refresh = _issue_session_tokens(
        db, user, user_agent=user_agent, ip_address=ip_address
    )
    db.commit()
    db.refresh(user)
    return user, access_token, raw_refresh


def rotate_refresh_token(
    db: Session,
    *,
    raw_refresh_token: str,
    user_agent: str | None = None,
    ip_address: str | None = None,
) -> tuple[User, str, str]:
    token_digest = hash_token(raw_refresh_token)
    sess = db.execute(select(UserSession).where(UserSession.token_hash == token_digest)).scalar_one_or_none()
    if not sess:
        raise AppError("INVALID_REFRESH_TOKEN", "Refresh token is invalid.", status.HTTP_401_UNAUTHORIZED)

    now = utcnow()
    expires_at = sess.expires_at if sess.expires_at.tzinfo else sess.expires_at.replace(tzinfo=UTC)
    if sess.revoked_at is not None or expires_at < now:
        # Token reuse or expired token: revoke entire family for safety
        family_sessions = (
            db.execute(select(UserSession).where(UserSession.family_id == sess.family_id)).scalars().all()
        )
        for fam_sess in family_sessions:
            if fam_sess.revoked_at is None:
                fam_sess.revoked_at = now
        db.commit()
        raise AppError("SESSION_REVOKED", "Refresh session has expired or been revoked.", status.HTTP_401_UNAUTHORIZED)

    sess.revoked_at = now
    user = db.execute(select(User).where(User.id == sess.user_id)).scalar_one_or_none()
    if not user or not user.is_active:
        db.commit()
        raise AppError("ACCOUNT_DISABLED", "Account is unavailable.", status.HTTP_401_UNAUTHORIZED)

    access_token, new_refresh = _issue_session_tokens(
        db,
        user,
        family_id=sess.family_id,
        user_agent=user_agent,
        ip_address=ip_address,
    )
    db.commit()
    return user, access_token, new_refresh


def revoke_refresh_token(db: Session, raw_refresh_token: str | None) -> None:
    if not raw_refresh_token:
        return
    token_digest = hash_token(raw_refresh_token)
    sess = db.execute(select(UserSession).where(UserSession.token_hash == token_digest)).scalar_one_or_none()
    if sess:
        now = utcnow()
        family_sessions = (
            db.execute(select(UserSession).where(UserSession.family_id == sess.family_id)).scalars().all()
        )
        for fam_sess in family_sessions:
            if fam_sess.revoked_at is None:
                fam_sess.revoked_at = now
        db.commit()


def create_password_reset(db: Session, email: str) -> str | None:
    normalized_email = email.strip().lower()
    user = db.execute(select(User).where(User.email == normalized_email)).scalar_one_or_none()
    if not user:
        return None
    raw_token = generate_opaque_token(32)
    reset = PasswordResetToken(
        user_id=user.id,
        token_hash=hash_token(raw_token),
        expires_at=utcnow() + timedelta(hours=1),
    )
    db.add(reset)
    db.commit()
    return raw_token


def reset_password_with_token(db: Session, *, raw_token: str, new_password: str) -> None:
    digest = hash_token(raw_token)
    record = db.execute(select(PasswordResetToken).where(PasswordResetToken.token_hash == digest)).scalar_one_or_none()
    now = utcnow()
    if not record or record.used_at is not None:
        raise AppError("INVALID_RESET_TOKEN", "Password reset token is invalid or already used.", status.HTTP_400_BAD_REQUEST)
    expires_at = record.expires_at if record.expires_at.tzinfo else record.expires_at.replace(tzinfo=UTC)
    if expires_at < now:
        raise AppError("EXPIRED_RESET_TOKEN", "Password reset token has expired.", status.HTTP_400_BAD_REQUEST)

    user = db.execute(select(User).where(User.id == record.user_id)).scalar_one()
    user.password_hash = hash_password(new_password)
    record.used_at = now

    # Revoke all active refresh sessions after password reset
    sessions = db.execute(select(UserSession).where(UserSession.user_id == user.id)).scalars().all()
    for s in sessions:
        if s.revoked_at is None:
            s.revoked_at = now
    db.commit()
