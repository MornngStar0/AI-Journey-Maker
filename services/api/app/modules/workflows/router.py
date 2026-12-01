from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db, utcnow
from app.core.exceptions import AppError
from app.models.capture import Project
from app.models.workflow import (
    Comment,
    EvidenceLink,
    ReviewRecord,
    Workflow,
    WorkflowEdge,
    WorkflowStep,
    WorkflowVersion,
)
from app.modules.audit.service import record_audit_log
from app.modules.auth.dependencies import OrgContext, get_org_context, require_org_role
from app.modules.workflows.schemas import (
    CommentCreate,
    CommentRead,
    EdgeCreate,
    EdgeRead,
    EvidenceCreate,
    EvidenceRead,
    ReviewDecisionRequest,
    ReviewRecordRead,
    StepCreate,
    StepRead,
    StepUpdate,
    WorkflowCreate,
    WorkflowRead,
    WorkflowVersionRead,
    WorkflowVersionUpdate,
)
from app.security.rbac import (
    ISSUE_REPORT_ROLES,
    WORKFLOW_APPROVE_ROLES,
    WORKFLOW_EDIT_ROLES,
)

router = APIRouter(tags=["workflows"])


def _to_workflow_read(db: Session, wf: Workflow) -> WorkflowRead:
    versions = (
        db.execute(
            select(WorkflowVersion)
            .where(WorkflowVersion.workflow_id == wf.id, WorkflowVersion.organization_id == wf.organization_id)
            .order_by(WorkflowVersion.version_number.desc())
        )
        .scalars()
        .all()
    )
    return WorkflowRead(
        id=wf.id,
        organization_id=wf.organization_id,
        project_id=wf.project_id,
        environment_id=wf.environment_id,
        source_session_id=wf.source_session_id,
        name=wf.name,
        module=wf.module,
        summary=wf.summary,
        status=wf.status,
        current_version_id=wf.current_version_id,
        created_at=wf.created_at,
        updated_at=wf.updated_at,
        versions=[
            {
                "id": str(v.id),
                "version_number": v.version_number,
                "status": v.status,
                "is_immutable": v.is_immutable,
                "created_at": v.created_at.isoformat(),
                "approved_at": v.approved_at.isoformat() if v.approved_at else None,
            }
            for v in versions
        ],
    )


def _to_version_read(db: Session, v: WorkflowVersion) -> WorkflowVersionRead:
    steps = (
        db.execute(
            select(WorkflowStep)
            .where(WorkflowStep.version_id == v.id, WorkflowStep.organization_id == v.organization_id)
            .order_by(WorkflowStep.sequence_number.asc())
        )
        .scalars()
        .all()
    )
    edges = (
        db.execute(
            select(WorkflowEdge).where(WorkflowEdge.version_id == v.id, WorkflowEdge.organization_id == v.organization_id)
        )
        .scalars()
        .all()
    )
    ev_rows = (
        db.execute(
            select(EvidenceLink).where(EvidenceLink.version_id == v.id, EvidenceLink.organization_id == v.organization_id)
        )
        .scalars()
        .all()
    )
    ev_by_step: dict[UUID, list[EvidenceRead]] = {}
    for ev in ev_rows:
        ev_by_step.setdefault(ev.step_id, []).append(
            EvidenceRead(
                id=ev.id,
                step_id=ev.step_id,
                evidence_type=ev.evidence_type,
                target_id=ev.target_id,
                media_timestamp_ms=ev.media_timestamp_ms,
                excerpt=ev.excerpt,
                confidence=ev.confidence,
                created_at=ev.created_at,
            )
        )

    reviews = (
        db.execute(
            select(ReviewRecord)
            .where(ReviewRecord.version_id == v.id)
            .order_by(ReviewRecord.created_at.desc())
        )
        .scalars()
        .all()
    )
    comments = (
        db.execute(
            select(Comment)
            .where(Comment.version_id == v.id)
            .order_by(Comment.created_at.asc())
        )
        .scalars()
        .all()
    )

    return WorkflowVersionRead(
        id=v.id,
        organization_id=v.organization_id,
        workflow_id=v.workflow_id,
        version_number=v.version_number,
        schema_version=v.schema_version,
        status=v.status,
        is_immutable=v.is_immutable,
        ai_metadata=v.ai_metadata,
        validation_report=v.validation_report,
        created_by=v.created_by,
        approved_by=v.approved_by,
        approved_at=v.approved_at,
        created_at=v.created_at,
        updated_at=v.updated_at,
        steps=[
            StepRead(
                id=s.id,
                version_id=s.version_id,
                step_key=s.step_key,
                sequence_number=s.sequence_number,
                node_type=s.node_type,
                title=s.title,
                actor=s.actor,
                module=s.module,
                action=s.action,
                observed_result=s.observed_result,
                expected_result=s.expected_result,
                preconditions=s.preconditions,
                postconditions=s.postconditions,
                business_rules=s.business_rules,
                branch_conditions=s.branch_conditions,
                unknowns=s.unknowns,
                confidence=s.confidence,
                review_status=s.review_status,
                position_x=s.position_x,
                position_y=s.position_y,
                evidence_links=ev_by_step.get(s.id, []),
            )
            for s in steps
        ],
        edges=[
            EdgeRead(
                id=e.id,
                version_id=e.version_id,
                source_step_id=e.source_step_id,
                target_step_id=e.target_step_id,
                edge_type=e.edge_type,
                label=e.label,
                condition_expression=e.condition_expression,
            )
            for e in edges
        ],
        reviews=[
            ReviewRecordRead(
                id=r.id,
                version_id=r.version_id,
                reviewer_id=r.reviewer_id,
                decision=r.decision,
                summary_notes=r.summary_notes,
                created_at=r.created_at,
            )
            for r in reviews
        ],
        comments=[
            CommentRead(
                id=c.id,
                version_id=c.version_id,
                step_id=c.step_id,
                author_id=c.author_id,
                body=c.body,
                resolved=c.resolved,
                created_at=c.created_at,
            )
            for c in comments
        ],
    )


def _assert_mutable(v: WorkflowVersion) -> None:
    if v.is_immutable or v.status == "approved":
        raise AppError(
            "IMMUTABLE_VERSION",
            "Approved workflow versions are immutable. Create a new draft version to make edits.",
            status.HTTP_409_CONFLICT,
        )


@router.post("/workflows", response_model=WorkflowRead, status_code=status.HTTP_201_CREATED)
def create_workflow(
    payload: WorkflowCreate,
    ctx: OrgContext = Depends(require_org_role(WORKFLOW_EDIT_ROLES)),
    db: Session = Depends(get_db),
) -> WorkflowRead:
    proj = db.execute(
        select(Project).where(Project.id == payload.project_id, Project.organization_id == ctx.organization_id)
    ).scalar_one_or_none()
    if not proj:
        raise AppError("NOT_FOUND", "Project not found.", status.HTTP_404_NOT_FOUND)

    wf = Workflow(
        organization_id=ctx.organization_id,
        project_id=proj.id,
        environment_id=payload.environment_id,
        source_session_id=payload.source_session_id,
        name=payload.name.strip(),
        module=payload.module.strip(),
        summary=payload.summary,
        status="draft",
        created_by=ctx.user.id,
    )
    db.add(wf)
    db.flush()
    ver = WorkflowVersion(
        organization_id=ctx.organization_id,
        workflow_id=wf.id,
        version_number=1,
        schema_version="1.0",
        status="draft",
        is_immutable=False,
        created_by=ctx.user.id,
    )
    db.add(ver)
    db.flush()
    db.add(
        WorkflowStep(
            organization_id=ctx.organization_id,
            version_id=ver.id,
            step_key="step_001",
            sequence_number=1,
            node_type="start",
            title=f"Start {wf.name}",
            actor="User",
            action="Initiate workflow",
            position_x=160.0,
            position_y=80.0,
        )
    )
    wf.current_version_id = ver.id
    db.commit()
    db.refresh(wf)
    return _to_workflow_read(db, wf)


@router.get("/workflows", response_model=list[WorkflowRead])
def list_workflows(
    project_id: UUID | None = Query(None),
    status_filter: str | None = Query(None, alias="status"),
    ctx: OrgContext = Depends(get_org_context),
    db: Session = Depends(get_db),
) -> list[WorkflowRead]:
    stmt = select(Workflow).where(Workflow.organization_id == ctx.organization_id)
    if project_id:
        stmt = stmt.where(Workflow.project_id == project_id)
    if status_filter:
        stmt = stmt.where(Workflow.status == status_filter)
    rows = db.execute(stmt.order_by(Workflow.updated_at.desc()).limit(100)).scalars().all()
    return [_to_workflow_read(db, w) for w in rows]


@router.get("/workflows/{workflow_id}", response_model=WorkflowRead)
def get_workflow(
    workflow_id: UUID,
    ctx: OrgContext = Depends(get_org_context),
    db: Session = Depends(get_db),
) -> WorkflowRead:
    wf = db.execute(
        select(Workflow).where(Workflow.id == workflow_id, Workflow.organization_id == ctx.organization_id)
    ).scalar_one_or_none()
    if not wf:
        raise AppError("NOT_FOUND", "Workflow not found.", status.HTTP_404_NOT_FOUND)
    return _to_workflow_read(db, wf)


@router.post("/workflows/{workflow_id}/versions", response_model=WorkflowVersionRead, status_code=status.HTTP_201_CREATED)
def create_new_draft_version(
    workflow_id: UUID,
    ctx: OrgContext = Depends(require_org_role(WORKFLOW_EDIT_ROLES)),
    db: Session = Depends(get_db),
) -> WorkflowVersionRead:
    wf = db.execute(
        select(Workflow).where(Workflow.id == workflow_id, Workflow.organization_id == ctx.organization_id)
    ).scalar_one_or_none()
    if not wf:
        raise AppError("NOT_FOUND", "Workflow not found.", status.HTTP_404_NOT_FOUND)

    versions = (
        db.execute(
            select(WorkflowVersion)
            .where(WorkflowVersion.workflow_id == wf.id)
            .order_by(WorkflowVersion.version_number.desc())
        )
        .scalars()
        .all()
    )
    latest = versions[0] if versions else None
    next_num = (latest.version_number + 1) if latest else 1

    new_ver = WorkflowVersion(
        organization_id=ctx.organization_id,
        workflow_id=wf.id,
        version_number=next_num,
        schema_version="1.0",
        status="draft",
        is_immutable=False,
        ai_metadata=latest.ai_metadata if latest else {},
        validation_report=latest.validation_report if latest else {},
        created_by=ctx.user.id,
    )
    db.add(new_ver)
    db.flush()

    if latest:
        old_steps = db.execute(select(WorkflowStep).where(WorkflowStep.version_id == latest.id)).scalars().all()
        id_map: dict[UUID, WorkflowStep] = {}
        for s in old_steps:
            cloned = WorkflowStep(
                organization_id=ctx.organization_id,
                version_id=new_ver.id,
                step_key=s.step_key,
                sequence_number=s.sequence_number,
                node_type=s.node_type,
                title=s.title,
                actor=s.actor,
                module=s.module,
                action=s.action,
                observed_result=s.observed_result,
                expected_result=s.expected_result,
                preconditions=list(s.preconditions),
                postconditions=list(s.postconditions),
                business_rules=list(s.business_rules),
                branch_conditions=list(s.branch_conditions),
                unknowns=list(s.unknowns),
                confidence=s.confidence,
                review_status="needs_review",
                position_x=s.position_x,
                position_y=s.position_y,
            )
            db.add(cloned)
            db.flush()
            id_map[s.id] = cloned

        old_edges = db.execute(select(WorkflowEdge).where(WorkflowEdge.version_id == latest.id)).scalars().all()
        for e in old_edges:
            if e.source_step_id in id_map and e.target_step_id in id_map:
                db.add(
                    WorkflowEdge(
                        organization_id=ctx.organization_id,
                        version_id=new_ver.id,
                        source_step_id=id_map[e.source_step_id].id,
                        target_step_id=id_map[e.target_step_id].id,
                        edge_type=e.edge_type,
                        label=e.label,
                        condition_expression=e.condition_expression,
                    )
                )

        old_ev = db.execute(select(EvidenceLink).where(EvidenceLink.version_id == latest.id)).scalars().all()
        for ev in old_ev:
            if ev.step_id in id_map:
                db.add(
                    EvidenceLink(
                        organization_id=ctx.organization_id,
                        session_id=ev.session_id,
                        version_id=new_ver.id,
                        step_id=id_map[ev.step_id].id,
                        evidence_type=ev.evidence_type,
                        target_id=ev.target_id,
                        media_timestamp_ms=ev.media_timestamp_ms,
                        excerpt=ev.excerpt,
                        confidence=ev.confidence,
                        created_by=ev.created_by,
                    )
                )

    wf.current_version_id = new_ver.id
    wf.status = "draft"
    db.commit()
    db.refresh(new_ver)
    return _to_version_read(db, new_ver)


@router.get("/versions/{version_id}", response_model=WorkflowVersionRead)
def get_version(
    version_id: UUID,
    ctx: OrgContext = Depends(get_org_context),
    db: Session = Depends(get_db),
) -> WorkflowVersionRead:
    ver = db.execute(
        select(WorkflowVersion).where(
            WorkflowVersion.id == version_id, WorkflowVersion.organization_id == ctx.organization_id
        )
    ).scalar_one_or_none()
    if not ver:
        raise AppError("NOT_FOUND", "Workflow version not found.", status.HTTP_404_NOT_FOUND)
    return _to_version_read(db, ver)


@router.patch("/versions/{version_id}", response_model=WorkflowVersionRead)
def update_version(
    version_id: UUID,
    payload: WorkflowVersionUpdate,
    ctx: OrgContext = Depends(require_org_role(WORKFLOW_EDIT_ROLES)),
    db: Session = Depends(get_db),
) -> WorkflowVersionRead:
    ver = db.execute(
        select(WorkflowVersion).where(
            WorkflowVersion.id == version_id, WorkflowVersion.organization_id == ctx.organization_id
        )
    ).scalar_one_or_none()
    if not ver:
        raise AppError("NOT_FOUND", "Workflow version not found.", status.HTTP_404_NOT_FOUND)
    _assert_mutable(ver)

    if payload.steps is not None:
        existing = db.execute(select(WorkflowStep).where(WorkflowStep.version_id == ver.id)).scalars().all()
        by_key = {s.step_key: s for s in existing}
        for s in payload.steps:
            if s.step_key in by_key:
                row = by_key[s.step_key]
                row.sequence_number = s.sequence_number
                row.node_type = s.node_type
                row.title = s.title
                row.actor = s.actor
                row.module = s.module
                row.action = s.action
                row.observed_result = s.observed_result
                row.expected_result = s.expected_result
                row.preconditions = s.preconditions
                row.postconditions = s.postconditions
                row.business_rules = s.business_rules
                row.branch_conditions = s.branch_conditions
                row.unknowns = s.unknowns
                row.review_status = s.review_status
                row.position_x = s.position_x
                row.position_y = s.position_y
            else:
                db.add(
                    WorkflowStep(
                        organization_id=ctx.organization_id,
                        version_id=ver.id,
                        step_key=s.step_key,
                        sequence_number=s.sequence_number,
                        node_type=s.node_type,
                        title=s.title,
                        actor=s.actor,
                        module=s.module,
                        action=s.action,
                        observed_result=s.observed_result,
                        expected_result=s.expected_result,
                        preconditions=s.preconditions,
                        postconditions=s.postconditions,
                        business_rules=s.business_rules,
                        branch_conditions=s.branch_conditions,
                        unknowns=s.unknowns,
                        confidence=s.confidence,
                        review_status=s.review_status,
                        position_x=s.position_x,
                        position_y=s.position_y,
                    )
                )
        db.flush()

    db.commit()
    db.refresh(ver)
    return _to_version_read(db, ver)


@router.post("/versions/{version_id}/steps", response_model=StepRead, status_code=status.HTTP_201_CREATED)
def add_step(
    version_id: UUID,
    payload: StepCreate,
    ctx: OrgContext = Depends(require_org_role(WORKFLOW_EDIT_ROLES)),
    db: Session = Depends(get_db),
) -> StepRead:
    ver = db.execute(
        select(WorkflowVersion).where(
            WorkflowVersion.id == version_id, WorkflowVersion.organization_id == ctx.organization_id
        )
    ).scalar_one_or_none()
    if not ver:
        raise AppError("NOT_FOUND", "Workflow version not found.", status.HTTP_404_NOT_FOUND)
    _assert_mutable(ver)

    step = WorkflowStep(
        organization_id=ctx.organization_id,
        version_id=ver.id,
        step_key=payload.step_key,
        sequence_number=payload.sequence_number,
        node_type=payload.node_type,
        title=payload.title,
        actor=payload.actor,
        module=payload.module,
        action=payload.action,
        observed_result=payload.observed_result,
        expected_result=payload.expected_result,
        preconditions=payload.preconditions,
        postconditions=payload.postconditions,
        business_rules=payload.business_rules,
        branch_conditions=payload.branch_conditions,
        unknowns=payload.unknowns,
        confidence=payload.confidence,
        review_status=payload.review_status,
        position_x=payload.position_x,
        position_y=payload.position_y,
    )
    db.add(step)
    db.commit()
    db.refresh(step)
    return StepRead(
        id=step.id,
        version_id=step.version_id,
        step_key=step.step_key,
        sequence_number=step.sequence_number,
        node_type=step.node_type,
        title=step.title,
        actor=step.actor,
        module=step.module,
        action=step.action,
        observed_result=step.observed_result,
        expected_result=step.expected_result,
        preconditions=step.preconditions,
        postconditions=step.postconditions,
        business_rules=step.business_rules,
        branch_conditions=step.branch_conditions,
        unknowns=step.unknowns,
        confidence=step.confidence,
        review_status=step.review_status,
        position_x=step.position_x,
        position_y=step.position_y,
        evidence_links=[],
    )


@router.patch("/versions/{version_id}/steps/{step_id}", response_model=StepRead)
def update_step(
    version_id: UUID,
    step_id: UUID,
    payload: StepUpdate,
    ctx: OrgContext = Depends(require_org_role(WORKFLOW_EDIT_ROLES)),
    db: Session = Depends(get_db),
) -> StepRead:
    ver = db.execute(
        select(WorkflowVersion).where(
            WorkflowVersion.id == version_id, WorkflowVersion.organization_id == ctx.organization_id
        )
    ).scalar_one_or_none()
    if not ver:
        raise AppError("NOT_FOUND", "Workflow version not found.", status.HTTP_404_NOT_FOUND)
    _assert_mutable(ver)

    step = db.execute(
        select(WorkflowStep).where(
            WorkflowStep.id == step_id,
            WorkflowStep.version_id == ver.id,
            WorkflowStep.organization_id == ctx.organization_id,
        )
    ).scalar_one_or_none()
    if not step:
        raise AppError("NOT_FOUND", "Workflow step not found.", status.HTTP_404_NOT_FOUND)

    for field, val in payload.model_dump(exclude_unset=True).items():
        setattr(step, field, val)
    db.commit()
    db.refresh(step)
    evs = db.execute(select(EvidenceLink).where(EvidenceLink.step_id == step.id)).scalars().all()
    return StepRead(
        id=step.id,
        version_id=step.version_id,
        step_key=step.step_key,
        sequence_number=step.sequence_number,
        node_type=step.node_type,
        title=step.title,
        actor=step.actor,
        module=step.module,
        action=step.action,
        observed_result=step.observed_result,
        expected_result=step.expected_result,
        preconditions=step.preconditions,
        postconditions=step.postconditions,
        business_rules=step.business_rules,
        branch_conditions=step.branch_conditions,
        unknowns=step.unknowns,
        confidence=step.confidence,
        review_status=step.review_status,
        position_x=step.position_x,
        position_y=step.position_y,
        evidence_links=[
            EvidenceRead(
                id=e.id,
                step_id=e.step_id,
                evidence_type=e.evidence_type,
                target_id=e.target_id,
                media_timestamp_ms=e.media_timestamp_ms,
                excerpt=e.excerpt,
                confidence=e.confidence,
                created_at=e.created_at,
            )
            for e in evs
        ],
    )


@router.post("/versions/{version_id}/edges", response_model=EdgeRead, status_code=status.HTTP_201_CREATED)
def create_edge(
    version_id: UUID,
    payload: EdgeCreate,
    ctx: OrgContext = Depends(require_org_role(WORKFLOW_EDIT_ROLES)),
    db: Session = Depends(get_db),
) -> EdgeRead:
    ver = db.execute(
        select(WorkflowVersion).where(
            WorkflowVersion.id == version_id, WorkflowVersion.organization_id == ctx.organization_id
        )
    ).scalar_one_or_none()
    if not ver:
        raise AppError("NOT_FOUND", "Workflow version not found.", status.HTTP_404_NOT_FOUND)
    _assert_mutable(ver)

    edge = WorkflowEdge(
        organization_id=ctx.organization_id,
        version_id=ver.id,
        source_step_id=payload.source_step_id,
        target_step_id=payload.target_step_id,
        edge_type=payload.edge_type,
        label=payload.label,
        condition_expression=payload.condition_expression,
    )
    db.add(edge)
    db.commit()
    db.refresh(edge)
    return EdgeRead(
        id=edge.id,
        version_id=edge.version_id,
        source_step_id=edge.source_step_id,
        target_step_id=edge.target_step_id,
        edge_type=edge.edge_type,
        label=edge.label,
        condition_expression=edge.condition_expression,
    )


@router.get("/steps/{step_id}/evidence", response_model=list[EvidenceRead])
def get_step_evidence(
    step_id: UUID,
    ctx: OrgContext = Depends(get_org_context),
    db: Session = Depends(get_db),
) -> list[EvidenceRead]:
    rows = (
        db.execute(
            select(EvidenceLink).where(
                EvidenceLink.step_id == step_id, EvidenceLink.organization_id == ctx.organization_id
            )
        )
        .scalars()
        .all()
    )
    return [
        EvidenceRead(
            id=e.id,
            step_id=e.step_id,
            evidence_type=e.evidence_type,
            target_id=e.target_id,
            media_timestamp_ms=e.media_timestamp_ms,
            excerpt=e.excerpt,
            confidence=e.confidence,
            created_at=e.created_at,
        )
        for e in rows
    ]


@router.post("/steps/{step_id}/evidence", response_model=EvidenceRead, status_code=status.HTTP_201_CREATED)
def add_step_evidence(
    step_id: UUID,
    payload: EvidenceCreate,
    ctx: OrgContext = Depends(require_org_role(WORKFLOW_EDIT_ROLES)),
    db: Session = Depends(get_db),
) -> EvidenceRead:
    step = db.execute(
        select(WorkflowStep).where(WorkflowStep.id == step_id, WorkflowStep.organization_id == ctx.organization_id)
    ).scalar_one_or_none()
    if not step:
        raise AppError("NOT_FOUND", "Workflow step not found.", status.HTTP_404_NOT_FOUND)
    ver = db.execute(select(WorkflowVersion).where(WorkflowVersion.id == step.version_id)).scalar_one()
    _assert_mutable(ver)

    ev = EvidenceLink(
        organization_id=ctx.organization_id,
        version_id=ver.id,
        step_id=step.id,
        evidence_type=payload.evidence_type,
        target_id=payload.target_id,
        media_timestamp_ms=payload.media_timestamp_ms,
        excerpt=payload.excerpt,
        confidence=1.0,
        created_by=ctx.user.id,
    )
    db.add(ev)
    db.commit()
    db.refresh(ev)
    return EvidenceRead(
        id=ev.id,
        step_id=ev.step_id,
        evidence_type=ev.evidence_type,
        target_id=ev.target_id,
        media_timestamp_ms=ev.media_timestamp_ms,
        excerpt=ev.excerpt,
        confidence=ev.confidence,
        created_at=ev.created_at,
    )


@router.post("/versions/{version_id}/submit-review", response_model=WorkflowVersionRead)
def submit_review(
    version_id: UUID,
    payload: ReviewDecisionRequest,
    ctx: OrgContext = Depends(require_org_role(WORKFLOW_EDIT_ROLES)),
    db: Session = Depends(get_db),
) -> WorkflowVersionRead:
    ver = db.execute(
        select(WorkflowVersion).where(
            WorkflowVersion.id == version_id, WorkflowVersion.organization_id == ctx.organization_id
        )
    ).scalar_one_or_none()
    if not ver:
        raise AppError("NOT_FOUND", "Workflow version not found.", status.HTTP_404_NOT_FOUND)
    _assert_mutable(ver)
    ver.status = "in_review"
    db.add(
        ReviewRecord(
            organization_id=ctx.organization_id,
            version_id=ver.id,
            reviewer_id=ctx.user.id,
            decision="submitted",
            summary_notes=payload.notes,
        )
    )
    db.commit()
    return _to_version_read(db, ver)


@router.post("/versions/{version_id}/approve", response_model=WorkflowVersionRead)
def approve_version(
    version_id: UUID,
    payload: ReviewDecisionRequest,
    ctx: OrgContext = Depends(require_org_role(WORKFLOW_APPROVE_ROLES)),
    db: Session = Depends(get_db),
) -> WorkflowVersionRead:
    ver = db.execute(
        select(WorkflowVersion).where(
            WorkflowVersion.id == version_id, WorkflowVersion.organization_id == ctx.organization_id
        )
    ).scalar_one_or_none()
    if not ver:
        raise AppError("NOT_FOUND", "Workflow version not found.", status.HTTP_404_NOT_FOUND)
    if ver.is_immutable and ver.status == "approved":
        return _to_version_read(db, ver)

    ver.status = "approved"
    ver.is_immutable = True
    ver.approved_by = ctx.user.id
    ver.approved_at = utcnow()
    wf = db.execute(select(Workflow).where(Workflow.id == ver.workflow_id)).scalar_one()
    wf.status = "approved"
    wf.current_version_id = ver.id

    db.add(
        ReviewRecord(
            organization_id=ctx.organization_id,
            version_id=ver.id,
            reviewer_id=ctx.user.id,
            decision="approved",
            summary_notes=payload.notes,
        )
    )
    record_audit_log(
        db,
        organization_id=ctx.organization_id,
        actor_user_id=ctx.user.id,
        action="workflow_version.approved",
        resource_type="workflow_version",
        resource_id=str(ver.id),
        ip_address=ctx.ip_address,
    )
    db.commit()
    db.refresh(ver)
    return _to_version_read(db, ver)


@router.post("/versions/{version_id}/request-changes", response_model=WorkflowVersionRead)
def request_changes(
    version_id: UUID,
    payload: ReviewDecisionRequest,
    ctx: OrgContext = Depends(require_org_role(WORKFLOW_APPROVE_ROLES)),
    db: Session = Depends(get_db),
) -> WorkflowVersionRead:
    ver = db.execute(
        select(WorkflowVersion).where(
            WorkflowVersion.id == version_id, WorkflowVersion.organization_id == ctx.organization_id
        )
    ).scalar_one_or_none()
    if not ver:
        raise AppError("NOT_FOUND", "Workflow version not found.", status.HTTP_404_NOT_FOUND)
    _assert_mutable(ver)
    ver.status = "changes_requested"
    db.add(
        ReviewRecord(
            organization_id=ctx.organization_id,
            version_id=ver.id,
            reviewer_id=ctx.user.id,
            decision="changes_requested",
            summary_notes=payload.notes,
        )
    )
    db.commit()
    return _to_version_read(db, ver)


@router.post("/versions/{version_id}/reject", response_model=WorkflowVersionRead)
def reject_version(
    version_id: UUID,
    payload: ReviewDecisionRequest,
    ctx: OrgContext = Depends(require_org_role(WORKFLOW_APPROVE_ROLES)),
    db: Session = Depends(get_db),
) -> WorkflowVersionRead:
    ver = db.execute(
        select(WorkflowVersion).where(
            WorkflowVersion.id == version_id, WorkflowVersion.organization_id == ctx.organization_id
        )
    ).scalar_one_or_none()
    if not ver:
        raise AppError("NOT_FOUND", "Workflow version not found.", status.HTTP_404_NOT_FOUND)
    _assert_mutable(ver)
    ver.status = "rejected"
    db.add(
        ReviewRecord(
            organization_id=ctx.organization_id,
            version_id=ver.id,
            reviewer_id=ctx.user.id,
            decision="rejected",
            summary_notes=payload.notes,
        )
    )
    db.commit()
    return _to_version_read(db, ver)


@router.post("/versions/{version_id}/comments", response_model=CommentRead, status_code=status.HTTP_201_CREATED)
def add_comment(
    version_id: UUID,
    payload: CommentCreate,
    ctx: OrgContext = Depends(require_org_role(ISSUE_REPORT_ROLES)),
    db: Session = Depends(get_db),
) -> CommentRead:
    ver = db.execute(
        select(WorkflowVersion).where(
            WorkflowVersion.id == version_id, WorkflowVersion.organization_id == ctx.organization_id
        )
    ).scalar_one_or_none()
    if not ver:
        raise AppError("NOT_FOUND", "Workflow version not found.", status.HTTP_404_NOT_FOUND)

    comment = Comment(
        organization_id=ctx.organization_id,
        version_id=ver.id,
        step_id=payload.step_id,
        author_id=ctx.user.id,
        body=payload.body,
        resolved=False,
    )
    db.add(comment)
    db.commit()
    db.refresh(comment)
    return CommentRead(
        id=comment.id,
        version_id=comment.version_id,
        step_id=comment.step_id,
        author_id=comment.author_id,
        body=comment.body,
        resolved=comment.resolved,
        created_at=comment.created_at,
    )
