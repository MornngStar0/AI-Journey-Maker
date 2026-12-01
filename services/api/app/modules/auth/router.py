
from fastapi import APIRouter, Cookie, Depends, Request, Response, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.exceptions import AppError
from app.core.logging import get_logger
from app.core.rate_limit import rate_limiter
from app.models.identity import User
from app.modules.auth.dependencies import get_current_user
from app.modules.auth.schemas import (
    AuthTokenResponse,
    ForgotPasswordRequest,
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    ResetPasswordRequest,
    UserRead,
)
from app.modules.auth.service import (
    authenticate_user,
    build_user_read,
    create_password_reset,
    register_user,
    reset_password_with_token,
    revoke_refresh_token,
    rotate_refresh_token,
)

logger = get_logger(__name__)
router = APIRouter(prefix="/auth", tags=["auth"])


def _set_auth_cookies(response: Response, access_token: str, refresh_token: str) -> None:
    settings = get_settings()
    response.set_cookie(
        key="ajm_access_token",
        value=access_token,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        max_age=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        path="/",
    )
    response.set_cookie(
        key="ajm_refresh_token",
        value=refresh_token,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
        path="/api/v1/auth",
    )


@router.post("/register", response_model=AuthTokenResponse, status_code=status.HTTP_201_CREATED)
def register(
    payload: RegisterRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> AuthTokenResponse:
    settings = get_settings()
    ip = request.client.host if request.client else "unknown"
    rate_limiter.check(f"register:{ip}", limit=settings.RATE_LIMIT_LOGIN_PER_MINUTE, window_seconds=60)
    user, access_token, refresh_token = register_user(
        db,
        email=payload.email,
        password=payload.password,
        full_name=payload.full_name,
        organization_name=payload.organization_name,
        user_agent=request.headers.get("user-agent"),
        ip_address=ip,
    )
    _set_auth_cookies(response, access_token, refresh_token)
    return AuthTokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        user=build_user_read(db, user),
    )


@router.post("/login", response_model=AuthTokenResponse)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> AuthTokenResponse:
    settings = get_settings()
    ip = request.client.host if request.client else "unknown"
    rate_limiter.check(f"login:{ip}:{payload.email.lower()}", limit=settings.RATE_LIMIT_LOGIN_PER_MINUTE, window_seconds=60)
    user, access_token, refresh_token = authenticate_user(
        db,
        email=payload.email,
        password=payload.password,
        user_agent=request.headers.get("user-agent"),
        ip_address=ip,
    )
    _set_auth_cookies(response, access_token, refresh_token)
    return AuthTokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        user=build_user_read(db, user),
    )


@router.post("/refresh", response_model=AuthTokenResponse)
def refresh(
    request: Request,
    response: Response,
    payload: RefreshRequest | None = None,
    ajm_refresh_token: str | None = Cookie(default=None),
    db: Session = Depends(get_db),
) -> AuthTokenResponse:
    raw = (payload.refresh_token if payload else None) or ajm_refresh_token
    if not raw:
        raise AppError("MISSING_REFRESH_TOKEN", "Refresh token is required.", status.HTTP_401_UNAUTHORIZED)
    ip = request.client.host if request.client else "unknown"
    user, access_token, new_refresh = rotate_refresh_token(
        db,
        raw_refresh_token=raw,
        user_agent=request.headers.get("user-agent"),
        ip_address=ip,
    )
    _set_auth_cookies(response, access_token, new_refresh)
    return AuthTokenResponse(
        access_token=access_token,
        refresh_token=new_refresh,
        user=build_user_read(db, user),
    )


@router.post("/logout")
def logout(
    response: Response,
    payload: RefreshRequest | None = None,
    ajm_refresh_token: str | None = Cookie(default=None),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    raw = (payload.refresh_token if payload else None) or ajm_refresh_token
    revoke_refresh_token(db, raw)
    response.delete_cookie("ajm_access_token", path="/")
    response.delete_cookie("ajm_refresh_token", path="/api/v1/auth")
    return {"status": "logged_out"}


@router.post("/forgot-password", status_code=status.HTTP_202_ACCEPTED)
def forgot_password(
    payload: ForgotPasswordRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> dict[str, str]:
    ip = request.client.host if request.client else "unknown"
    rate_limiter.check(f"forgot:{ip}", limit=10, window_seconds=60)
    token = create_password_reset(db, payload.email)
    settings = get_settings()
    if token and settings.APP_ENV == "development":
        logger.info("Development password reset token generated", extra={"extra_data": {"email": payload.email}})
    return {"status": "accepted", "message": "If an account exists, password reset instructions were issued."}


@router.post("/reset-password")
def reset_password(
    payload: ResetPasswordRequest,
    db: Session = Depends(get_db),
) -> dict[str, str]:
    reset_password_with_token(db, raw_token=payload.token, new_password=payload.new_password)
    return {"status": "password_reset"}


@router.get("/me", response_model=UserRead)
def get_me(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserRead:
    return build_user_read(db, user)
