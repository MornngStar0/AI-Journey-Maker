from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.exceptions import AppError
from app.models.capture import ApplicationEnvironment, Project
from app.modules.audit.service import record_audit_log
from app.modules.auth.dependencies import OrgContext, get_org_context, require_org_role
from app.modules.auth.service import slugify
from app.modules.projects.schemas import (
    EnvironmentCreate,
    EnvironmentRead,
    EnvironmentUpdate,
    PaginatedProjects,
    ProjectCreate,
    ProjectRead,
    ProjectUpdate,
)
from app.security.rbac import ADMIN_ROLES, PROJECT_WRITE_ROLES

router = APIRouter(tags=["projects"])


def _to_env_read(env: ApplicationEnvironment) -> EnvironmentRead:
    return EnvironmentRead(
        id=env.id,
        organization_id=env.organization_id,
        project_id=env.project_id,
        name=env.name,
        env_type=env.env_type,
        base_url=env.base_url,
        metadata=env.metadata_json,
        created_at=env.created_at,
    )


def _to_project_read(db: Session, proj: Project) -> ProjectRead:
    envs = (
        db.execute(
            select(ApplicationEnvironment)
            .where(
                ApplicationEnvironment.project_id == proj.id,
                ApplicationEnvironment.organization_id == proj.organization_id,
            )
            .order_by(ApplicationEnvironment.created_at.asc())
        )
        .scalars()
        .all()
    )
    return ProjectRead(
        id=proj.id,
        organization_id=proj.organization_id,
        name=proj.name,
        slug=proj.slug,
        description=proj.description,
        status=proj.status,
        created_by=proj.created_by,
        created_at=proj.created_at,
        updated_at=proj.updated_at,
        environments=[_to_env_read(e) for e in envs],
    )


@router.post("/projects", response_model=ProjectRead, status_code=status.HTTP_201_CREATED)
def create_project(
    payload: ProjectCreate,
    ctx: OrgContext = Depends(require_org_role(PROJECT_WRITE_ROLES)),
    db: Session = Depends(get_db),
) -> ProjectRead:
    base_slug = slugify(payload.name)
    slug = base_slug
    idx = 1
    while db.execute(
        select(Project).where(Project.organization_id == ctx.organization_id, Project.slug == slug)
    ).scalar_one_or_none():
        slug = f"{base_slug}-{idx}"
        idx += 1

    proj = Project(
        organization_id=ctx.organization_id,
        name=payload.name.strip(),
        slug=slug,
        description=payload.description,
        status="active",
        created_by=ctx.user.id,
    )
    db.add(proj)
    db.flush()
    # Provision default QA environment (including optional launch URL) for smooth onboarding
    base_url = payload.base_url.strip() if payload.base_url and payload.base_url.strip() else None
    db.add(
        ApplicationEnvironment(
            organization_id=ctx.organization_id,
            project_id=proj.id,
            name="QA",
            env_type="qa",
            base_url=base_url,
        )
    )
    record_audit_log(
        db,
        organization_id=ctx.organization_id,
        actor_user_id=ctx.user.id,
        action="project.created",
        resource_type="project",
        resource_id=str(proj.id),
        ip_address=ctx.ip_address,
    )
    db.commit()
    db.refresh(proj)
    return _to_project_read(db, proj)


@router.get("/projects", response_model=PaginatedProjects)
def list_projects(
    q: str | None = Query(None),
    status_filter: str | None = Query(None, alias="status"),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    ctx: OrgContext = Depends(get_org_context),
    db: Session = Depends(get_db),
) -> PaginatedProjects:
    stmt = select(Project).where(Project.organization_id == ctx.organization_id)
    count_stmt = select(func.count()).select_from(Project).where(Project.organization_id == ctx.organization_id)
    if q:
        pattern = f"%{q.strip()}%"
        stmt = stmt.where(Project.name.ilike(pattern))
        count_stmt = count_stmt.where(Project.name.ilike(pattern))
    if status_filter:
        stmt = stmt.where(Project.status == status_filter)
        count_stmt = count_stmt.where(Project.status == status_filter)
    total = db.execute(count_stmt).scalar_one()
    rows = (
        db.execute(stmt.order_by(Project.created_at.desc()).offset((page - 1) * page_size).limit(page_size))
        .scalars()
        .all()
    )
    return PaginatedProjects(
        items=[_to_project_read(db, p) for p in rows],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/projects/{project_id}", response_model=ProjectRead)
def get_project(
    project_id: UUID,
    ctx: OrgContext = Depends(get_org_context),
    db: Session = Depends(get_db),
) -> ProjectRead:
    proj = db.execute(
        select(Project).where(Project.id == project_id, Project.organization_id == ctx.organization_id)
    ).scalar_one_or_none()
    if not proj:
        raise AppError("NOT_FOUND", "Project not found.", status.HTTP_404_NOT_FOUND)
    return _to_project_read(db, proj)


@router.patch("/projects/{project_id}", response_model=ProjectRead)
def update_project(
    project_id: UUID,
    payload: ProjectUpdate,
    ctx: OrgContext = Depends(require_org_role(PROJECT_WRITE_ROLES)),
    db: Session = Depends(get_db),
) -> ProjectRead:
    proj = db.execute(
        select(Project).where(Project.id == project_id, Project.organization_id == ctx.organization_id)
    ).scalar_one_or_none()
    if not proj:
        raise AppError("NOT_FOUND", "Project not found.", status.HTTP_404_NOT_FOUND)
    if payload.name is not None:
        proj.name = payload.name.strip()
    if payload.description is not None:
        proj.description = payload.description
    if payload.status is not None:
        proj.status = payload.status
    record_audit_log(
        db,
        organization_id=ctx.organization_id,
        actor_user_id=ctx.user.id,
        action="project.updated",
        resource_type="project",
        resource_id=str(proj.id),
        ip_address=ctx.ip_address,
    )
    db.commit()
    db.refresh(proj)
    return _to_project_read(db, proj)


@router.delete("/projects/{project_id}")
def delete_project(
    project_id: UUID,
    ctx: OrgContext = Depends(require_org_role(ADMIN_ROLES)),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    proj = db.execute(
        select(Project).where(Project.id == project_id, Project.organization_id == ctx.organization_id)
    ).scalar_one_or_none()
    if not proj:
        raise AppError("NOT_FOUND", "Project not found.", status.HTTP_404_NOT_FOUND)
    proj.status = "archived"
    record_audit_log(
        db,
        organization_id=ctx.organization_id,
        actor_user_id=ctx.user.id,
        action="project.archived",
        resource_type="project",
        resource_id=str(proj.id),
        ip_address=ctx.ip_address,
    )
    db.commit()
    return {"status": "archived"}


@router.post("/projects/{project_id}/environments", response_model=EnvironmentRead, status_code=status.HTTP_201_CREATED)
def create_environment(
    project_id: UUID,
    payload: EnvironmentCreate,
    ctx: OrgContext = Depends(require_org_role(PROJECT_WRITE_ROLES)),
    db: Session = Depends(get_db),
) -> EnvironmentRead:
    proj = db.execute(
        select(Project).where(Project.id == project_id, Project.organization_id == ctx.organization_id)
    ).scalar_one_or_none()
    if not proj:
        raise AppError("NOT_FOUND", "Project not found.", status.HTTP_404_NOT_FOUND)
    existing = db.execute(
        select(ApplicationEnvironment).where(
            ApplicationEnvironment.project_id == project_id,
            ApplicationEnvironment.name == payload.name.strip(),
        )
    ).scalar_one_or_none()
    if existing:
        raise AppError("DUPLICATE_ENVIRONMENT", "Environment name already exists in this project.", status.HTTP_409_CONFLICT)

    env = ApplicationEnvironment(
        organization_id=ctx.organization_id,
        project_id=project_id,
        name=payload.name.strip(),
        env_type=payload.env_type,
        base_url=payload.base_url,
        metadata_json=payload.metadata,
    )
    db.add(env)
    db.commit()
    db.refresh(env)
    return _to_env_read(env)


@router.get("/projects/{project_id}/environments", response_model=list[EnvironmentRead])
def list_environments(
    project_id: UUID,
    ctx: OrgContext = Depends(get_org_context),
    db: Session = Depends(get_db),
) -> list[EnvironmentRead]:
    proj = db.execute(
        select(Project).where(Project.id == project_id, Project.organization_id == ctx.organization_id)
    ).scalar_one_or_none()
    if not proj:
        raise AppError("NOT_FOUND", "Project not found.", status.HTTP_404_NOT_FOUND)
    envs = (
        db.execute(
            select(ApplicationEnvironment)
            .where(
                ApplicationEnvironment.project_id == project_id,
                ApplicationEnvironment.organization_id == ctx.organization_id,
            )
            .order_by(ApplicationEnvironment.created_at.asc())
        )
        .scalars()
        .all()
    )
    return [_to_env_read(e) for e in envs]


@router.patch("/environments/{env_id}", response_model=EnvironmentRead)
def update_environment(
    env_id: UUID,
    payload: EnvironmentUpdate,
    ctx: OrgContext = Depends(require_org_role(PROJECT_WRITE_ROLES)),
    db: Session = Depends(get_db),
) -> EnvironmentRead:
    env = db.execute(
        select(ApplicationEnvironment).where(
            ApplicationEnvironment.id == env_id,
            ApplicationEnvironment.organization_id == ctx.organization_id,
        )
    ).scalar_one_or_none()
    if not env:
        raise AppError("NOT_FOUND", "Environment not found.", status.HTTP_404_NOT_FOUND)
    if payload.name is not None:
        env.name = payload.name.strip()
    if payload.env_type is not None:
        env.env_type = payload.env_type
    if payload.base_url is not None:
        env.base_url = payload.base_url
    if payload.metadata is not None:
        env.metadata_json = payload.metadata
    db.commit()
    db.refresh(env)
    return _to_env_read(env)
