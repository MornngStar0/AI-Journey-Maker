import json
from pathlib import Path
from typing import Any

import jsonschema
from app.models.capture import (
    CaptureEvent,
    CaptureSession,
    Screenshot,
    TranscriptSegment,
    VisualAnalysisResult,
)
from app.models.workflow import (
    EvidenceLink,
    Workflow,
    WorkflowEdge,
    WorkflowStep,
    WorkflowVersion,
)
from sqlalchemy import select
from sqlalchemy.orm import Session

from services.worker.prompts import PROMPT_VERSIONS
from services.worker.providers.factory import get_ai_provider

WORKFLOW_SCHEMA_PATH = (
    Path(__file__).resolve().parents[3] / "packages" / "workflow-schema" / "schema" / "workflow.v1.json"
)


def _load_workflow_schema() -> dict[str, Any]:
    return json.loads(WORKFLOW_SCHEMA_PATH.read_text(encoding="utf-8"))


def build_evidence_windows(db: Session, session: CaptureSession, window_ms: int = 10000) -> dict[str, Any]:
    events = (
        db.execute(
            select(CaptureEvent)
            .where(CaptureEvent.session_id == session.id, CaptureEvent.organization_id == session.organization_id)
            .order_by(CaptureEvent.sequence_number.asc())
        )
        .scalars()
        .all()
    )
    transcripts = (
        db.execute(
            select(TranscriptSegment)
            .where(
                TranscriptSegment.session_id == session.id,
                TranscriptSegment.organization_id == session.organization_id,
            )
            .order_by(TranscriptSegment.start_ms.asc())
        )
        .scalars()
        .all()
    )
    shots = (
        db.execute(
            select(Screenshot)
            .where(Screenshot.session_id == session.id, Screenshot.organization_id == session.organization_id)
            .order_by(Screenshot.relative_time_ms.asc())
        )
        .scalars()
        .all()
    )
    visuals = {
        v.screenshot_id: v
        for v in db.execute(
            select(VisualAnalysisResult).where(VisualAnalysisResult.session_id == session.id)
        )
        .scalars()
        .all()
    }

    max_time = max(
        [e.normalized_time_ms if e.normalized_time_ms is not None else e.relative_time_ms for e in events]
        + [t.end_ms for t in transcripts]
        + [s.normalized_time_ms if s.normalized_time_ms is not None else s.relative_time_ms for s in shots]
        + [0]
    )

    windows: list[dict[str, Any]] = []
    start = 0
    while start <= max_time or not windows:
        end = start + window_ms
        w_events = [
            {
                "id": str(e.id),
                "event_type": e.event_type,
                "page_url": e.page_url,
                "page_title": e.page_title,
                "element": e.element_json,
                "action": e.action_json,
                "payload": e.payload_json,
                "time_ms": e.normalized_time_ms if e.normalized_time_ms is not None else e.relative_time_ms,
            }
            for e in events
            if start <= (e.normalized_time_ms if e.normalized_time_ms is not None else e.relative_time_ms) < end
        ]
        w_transcripts = [
            {
                "id": str(t.id),
                "speaker_label": t.speaker_label,
                "text": t.text,
                "start_ms": t.start_ms,
                "end_ms": t.end_ms,
            }
            for t in transcripts
            if t.start_ms < end and t.end_ms >= start
        ]
        w_shots = [
            {
                "id": str(s.id),
                "ocr_text": s.ocr_text,
                "summary": visuals[s.id].summary_text if s.id in visuals else None,
                "time_ms": s.normalized_time_ms if s.normalized_time_ms is not None else s.relative_time_ms,
            }
            for s in shots
            if start <= (s.normalized_time_ms if s.normalized_time_ms is not None else s.relative_time_ms) < end
        ]
        if w_events or w_transcripts or w_shots:
            windows.append(
                {
                    "window_start_ms": start,
                    "window_end_ms": end,
                    "events": w_events,
                    "transcripts": w_transcripts,
                    "screenshots": w_shots,
                }
            )
        start = end
        if start > max_time:
            break

    allowlist = {
        "event": {str(e.id): e for e in events},
        "transcript": {str(t.id): t for t in transcripts},
        "screenshot": {str(s.id): s for s in shots},
    }
    return {"windows": windows, "allowlist": allowlist}


def run_ai_workflow_generation(db: Session, session: CaptureSession) -> dict[str, Any]:
    context = build_evidence_windows(db, session)
    windows = context["windows"]
    allowlist = context["allowlist"]

    provider = get_ai_provider()
    extraction = provider.extract_workflow(session_title=session.title, evidence_windows=windows)
    doc = extraction.workflow_doc

    # Validate against shared Workflow Schema v1.0
    schema = _load_workflow_schema()
    jsonschema.validate(instance=doc, schema=schema)

    # Check if workflow already exists for this session
    workflow = db.execute(
        select(Workflow).where(
            Workflow.source_session_id == session.id,
            Workflow.organization_id == session.organization_id,
        )
    ).scalar_one_or_none()
    if not workflow:
        workflow = Workflow(
            organization_id=session.organization_id,
            project_id=session.project_id,
            environment_id=session.environment_id,
            source_session_id=session.id,
            name=doc["journey_name"],
            module=doc.get("module") or "General",
            summary=doc.get("summary") or "",
            status="draft",
            created_by=session.created_by,
        )
        db.add(workflow)
        db.flush()

    existing_versions = (
        db.execute(select(WorkflowVersion).where(WorkflowVersion.workflow_id == workflow.id)).scalars().all()
    )
    next_version_num = max([v.version_number for v in existing_versions], default=0) + 1

    steps_data = doc.get("steps", [])
    edges_data = doc.get("edges", [])

    # Validate evidence coverage & strip hallucinated IDs
    hallucinated_refs: list[str] = []
    missing_evidence_steps: list[str] = []
    resolved_links_count = 0

    version = WorkflowVersion(
        organization_id=session.organization_id,
        workflow_id=workflow.id,
        version_number=next_version_num,
        schema_version="1.0",
        status="draft",
        is_immutable=False,
        ai_metadata={
            "provider": provider.name,
            "model_name": provider.model_name,
            "prompt_versions": {
                "workflow_extractor": PROMPT_VERSIONS["workflow_extractor"],
                "branch_detector": PROMPT_VERSIONS["branch_detector"],
                "evidence_validator": PROMPT_VERSIONS["evidence_validator"],
            },
            "usage": {
                "input_tokens": extraction.usage.input_tokens,
                "output_tokens": extraction.usage.output_tokens,
            },
        },
        validation_report={},
        created_by=session.created_by,
    )
    db.add(version)
    db.flush()

    step_by_key: dict[str, WorkflowStep] = {}
    for idx, s in enumerate(steps_data):
        step = WorkflowStep(
            organization_id=session.organization_id,
            version_id=version.id,
            step_key=s["step_key"],
            sequence_number=s["sequence_number"],
            node_type=s["node_type"],
            title=s["title"],
            actor=s.get("actor"),
            module=s.get("module"),
            action=s["action"],
            observed_result=s.get("observed_result"),
            expected_result=s.get("expected_result"),
            preconditions=s.get("preconditions", []),
            postconditions=s.get("postconditions", []),
            business_rules=s.get("business_rules", []),
            branch_conditions=s.get("branch_conditions", []),
            unknowns=s.get("unknowns", []),
            confidence=float(s.get("confidence", 0.0)),
            review_status=s.get("review_status", "needs_review"),
            position_x=120.0 + (idx % 3) * 320.0,
            position_y=80.0 + (idx // 3) * 200.0,
        )
        db.add(step)
        db.flush()
        step_by_key[step.step_key] = step

        # Resolve evidence references against session allowlist ONLY
        step_linked = 0
        for raw_ref in s.get("evidence_refs", []):
            if ":" not in raw_ref:
                hallucinated_refs.append(raw_ref)
                continue
            ref_type, ref_id = raw_ref.split(":", 1)
            if ref_type in allowlist and ref_id in allowlist[ref_type]:
                target_obj = allowlist[ref_type][ref_id]
                ts_ms = None
                excerpt = None
                if ref_type == "transcript":
                    ts_ms = target_obj.start_ms
                    excerpt = target_obj.text[:300]
                    ev_type = "transcript_segment"
                elif ref_type == "screenshot":
                    ts_ms = target_obj.relative_time_ms
                    excerpt = (target_obj.ocr_text or "Screenshot")[:300]
                    ev_type = "screenshot"
                else:
                    ts_ms = target_obj.relative_time_ms
                    excerpt = target_obj.action_json.get("description", "")[:300]
                    ev_type = f"{target_obj.platform}_event"

                db.add(
                    EvidenceLink(
                        organization_id=session.organization_id,
                        session_id=session.id,
                        version_id=version.id,
                        step_id=step.id,
                        evidence_type=ev_type,
                        target_id=ref_id,
                        media_timestamp_ms=ts_ms,
                        excerpt=excerpt,
                        confidence=step.confidence,
                    )
                )
                step_linked += 1
                resolved_links_count += 1
            else:
                hallucinated_refs.append(raw_ref)

        if step.node_type not in {"start", "end"} and step_linked == 0:
            missing_evidence_steps.append(step.step_key)

    for e in edges_data:
        src = step_by_key.get(e["source_step_key"])
        tgt = step_by_key.get(e["target_step_key"])
        if src and tgt:
            db.add(
                WorkflowEdge(
                    organization_id=session.organization_id,
                    version_id=version.id,
                    source_step_id=src.id,
                    target_step_id=tgt.id,
                    edge_type=e.get("edge_type", "next"),
                    label=e.get("label"),
                    condition_expression=e.get("condition_expression"),
                )
            )

    action_steps_count = sum(1 for s in steps_data if s["node_type"] not in {"start", "end"})
    evidence_coverage = (
        round((action_steps_count - len(missing_evidence_steps)) / action_steps_count, 2)
        if action_steps_count > 0
        else 1.0
    )
    version.validation_report = {
        "schema_valid": True,
        "evidence_coverage": evidence_coverage,
        "missing_evidence_steps": missing_evidence_steps,
        "hallucinated_refs_rejected": hallucinated_refs,
        "contradictions": extraction.contradictions,
        "gaps": extraction.gaps,
    }
    workflow.current_version_id = version.id
    db.commit()
    return {
        "workflow_id": str(workflow.id),
        "version_id": str(version.id),
        "steps_created": len(steps_data),
        "evidence_links_created": resolved_links_count,
        "evidence_coverage": evidence_coverage,
    }
