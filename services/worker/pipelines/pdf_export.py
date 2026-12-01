import base64
import csv
import html
import io
import json
from datetime import UTC, datetime
from uuid import UUID

from app.core.database import set_rls_org_context, utcnow
from app.models.capture import ApplicationEnvironment, Project, Screenshot
from app.models.identity import Organization, User
from app.models.workflow import (
    EvidenceLink,
    Export,
    ReviewRecord,
    Workflow,
    WorkflowEdge,
    WorkflowStep,
    WorkflowVersion,
)
from app.modules.uploads.storage import build_storage_key, get_storage_backend
from playwright.sync_api import sync_playwright
from sqlalchemy import select
from sqlalchemy.orm import Session


def _render_svg_diagram(steps: list[WorkflowStep], edges: list[WorkflowEdge]) -> str:
    width = 760
    row_h = 74
    height = max(140, len(steps) * row_h + 40)
    pos_map: dict[UUID, tuple[int, int]] = {}
    nodes_svg: list[str] = []
    for idx, step in enumerate(steps):
        x = 180
        y = 24 + idx * row_h
        pos_map[step.id] = (x + 200, y + 22)
        color = "#4F46E5" if step.node_type == "action" else ("#10B981" if step.node_type in {"start", "end"} else "#F59E0B")
        title = html.escape(f"{step.sequence_number}. {step.title[:48]}")
        nodes_svg.append(
            f'<rect x="{x}" y="{y}" width="400" height="44" rx="8" fill="#F8FAFC" stroke="{color}" stroke-width="2"/>'
            f'<text x="{x + 14}" y="{y + 27}" font-family="sans-serif" font-size="13" fill="#0F172A">{title}</text>'
        )
    edges_svg: list[str] = []
    for edge in edges:
        p1 = pos_map.get(edge.source_step_id)
        p2 = pos_map.get(edge.target_step_id)
        if p1 and p2:
            edges_svg.append(
                f'<line x1="{p1[0]}" y1="{p1[1] + 22}" x2="{p2[0]}" y2="{p2[1] - 22}" stroke="#64748B" stroke-width="1.5"/>'
            )
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}">{"".join(edges_svg)}{"".join(nodes_svg)}</svg>'


def build_workflow_html(db: Session, version: WorkflowVersion) -> str:
    workflow = db.execute(select(Workflow).where(Workflow.id == version.workflow_id)).scalar_one()
    org = db.execute(select(Organization).where(Organization.id == version.organization_id)).scalar_one()
    project = db.execute(select(Project).where(Project.id == workflow.project_id)).scalar_one()
    env = (
        db.execute(select(ApplicationEnvironment).where(ApplicationEnvironment.id == workflow.environment_id)).scalar_one_or_none()
        if workflow.environment_id
        else None
    )
    steps = (
        db.execute(
            select(WorkflowStep)
            .where(WorkflowStep.version_id == version.id)
            .order_by(WorkflowStep.sequence_number.asc())
        )
        .scalars()
        .all()
    )
    edges = db.execute(select(WorkflowEdge).where(WorkflowEdge.version_id == version.id)).scalars().all()
    evidence_rows = db.execute(select(EvidenceLink).where(EvidenceLink.version_id == version.id)).scalars().all()
    reviews = (
        db.execute(
            select(ReviewRecord)
            .where(ReviewRecord.version_id == version.id)
            .order_by(ReviewRecord.created_at.desc())
        )
        .scalars()
        .all()
    )
    approver = (
        db.execute(select(User).where(User.id == version.approved_by)).scalar_one_or_none()
        if version.approved_by
        else None
    )

    storage = get_storage_backend()
    shot_ids = {
        UUID(ev.target_id)
        for ev in evidence_rows
        if ev.evidence_type == "screenshot" and ev.target_id
    }
    shot_b64: dict[str, str] = {}
    if shot_ids:
        shots = db.execute(select(Screenshot).where(Screenshot.id.in_(shot_ids))).scalars().all()
        for sh in shots:
            if storage.exists(sh.storage_key):
                raw = storage.get_bytes(sh.storage_key)
                shot_b64[str(sh.id)] = "data:image/png;base64," + base64.b64encode(raw).decode("ascii")

    step_title_map = {s.id: f"{s.sequence_number}. {s.title}" for s in steps}
    ev_by_step: dict[UUID, list[EvidenceLink]] = {}
    for ev in evidence_rows:
        ev_by_step.setdefault(ev.step_id, []).append(ev)

    toc_items = "".join(
        f'<li><a href="#step-{html.escape(s.step_key)}">{s.sequence_number}. {html.escape(s.title)}</a></li>'
        for s in steps
    )

    step_blocks: list[str] = []
    for s in steps:
        evs = ev_by_step.get(s.id, [])
        screenshots_html = ""
        ev_list_html = ""
        for ev in evs:
            ev_list_html += (
                f"<li><strong>{html.escape(ev.evidence_type)}</strong>"
                + (f" ({ev.media_timestamp_ms} ms)" if ev.media_timestamp_ms is not None else "")
                + (f": {html.escape(ev.excerpt or '')}" if ev.excerpt else "")
                + "</li>"
            )
            if ev.evidence_type == "screenshot" and ev.target_id and ev.target_id in shot_b64:
                screenshots_html += f'<div class="shot"><img src="{shot_b64[ev.target_id]}" alt="Step Screenshot"/></div>'

        outgoing = [e for e in edges if e.source_step_id == s.id]
        branches_html = "".join(
            f"<li><strong>{html.escape(e.edge_type)}</strong> -> {html.escape(step_title_map.get(e.target_step_id, str(e.target_step_id)))}"
            + (f" ({html.escape(e.label)})" if e.label else "")
            + "</li>"
            for e in outgoing
        )

        step_blocks.append(
            f"""
            <section class="step-card" id="step-{html.escape(s.step_key)}">
              <div class="step-header">
                <span class="badge">{html.escape(s.node_type.upper())}</span>
                <h3>Step {s.sequence_number}: {html.escape(s.title)}</h3>
                <span class="meta">Actor: {html.escape(s.actor or 'Unspecified')} | Status: {html.escape(s.review_status)}</span>
              </div>
              <p><strong>Action:</strong> {html.escape(s.action)}</p>
              <div class="grid-2">
                <div><strong>Observed Result:</strong><p>{html.escape(s.observed_result or 'Not recorded')}</p></div>
                <div><strong>Expected Result:</strong><p>{html.escape(s.expected_result or 'Unknown / Not explicitly specified')}</p></div>
              </div>
              <div class="grid-2">
                <div><strong>Preconditions:</strong><ul>{''.join(f'<li>{html.escape(x)}</li>' for x in (s.preconditions or [])) or '<li>None specified</li>'}</ul></div>
                <div><strong>Postconditions:</strong><ul>{''.join(f'<li>{html.escape(x)}</li>' for x in (s.postconditions or [])) or '<li>None specified</li>'}</ul></div>
              </div>
              <div><strong>Business Rules:</strong><ul>{''.join(f'<li>{html.escape(x)}</li>' for x in (s.business_rules or [])) or '<li>None specified</li>'}</ul></div>
              <div><strong>Branches / Next Transitions:</strong><ul>{branches_html or '<li>Terminal step</li>'}</ul></div>
              <div><strong>Evidence References:</strong><ul>{ev_list_html or '<li>No attached evidence</li>'}</ul></div>
              {screenshots_html}
            </section>
            """
        )

    review_html = "".join(
        f"<li><strong>{html.escape(r.decision)}</strong> on {r.created_at.strftime('%Y-%m-%d %H:%M UTC')}: {html.escape(r.summary_notes or '')}</li>"
        for r in reviews
    )

    generated_at = datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S UTC")
    svg_diagram = _render_svg_diagram(steps, edges)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<title>{html.escape(workflow.name)} — v{version.version_number}</title>
<style>
  body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; color: #0F172A; margin: 28px; line-height: 1.5; font-size: 12px; }}
  h1 {{ font-size: 22px; margin-bottom: 4px; color: #1E1B4B; }}
  h2 {{ font-size: 16px; border-bottom: 1px solid #CBD5E1; padding-bottom: 4px; margin-top: 22px; }}
  h3 {{ font-size: 14px; margin: 4px 0; }}
  .cover {{ background: #F8FAFC; border: 1px solid #E2E8F0; border-radius: 8px; padding: 16px; margin-bottom: 18px; }}
  .meta-table {{ width: 100%; border-collapse: collapse; margin-top: 8px; }}
  .meta-table td {{ padding: 4px 8px; border: 1px solid #E2E8F0; }}
  .step-card {{ border: 1px solid #CBD5E1; border-radius: 8px; padding: 12px; margin-bottom: 14px; page-break-inside: avoid; }}
  .step-header {{ border-bottom: 1px solid #E2E8F0; padding-bottom: 6px; margin-bottom: 8px; }}
  .badge {{ display: inline-block; background: #EEF2FF; color: #4338CA; padding: 2px 6px; border-radius: 4px; font-weight: 600; font-size: 10px; }}
  .meta {{ color: #475569; font-size: 11px; }}
  .grid-2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }}
  .shot img {{ max-width: 100%; max-height: 280px; border: 1px solid #CBD5E1; border-radius: 4px; margin-top: 8px; }}
  ul {{ margin: 4px 0 8px 18px; padding: 0; }}
</style>
</head>
<body>
  <div class="cover">
    <h1>{html.escape(workflow.name)}</h1>
    <p>{html.escape(workflow.summary or 'Application Workflow Documentation')}</p>
    <table class="meta-table">
      <tr><td><strong>Organization</strong></td><td>{html.escape(org.name)}</td><td><strong>Project / Application</strong></td><td>{html.escape(project.name)}</td></tr>
      <tr><td><strong>Environment</strong></td><td>{html.escape(env.name if env else 'All Environments')}</td><td><strong>Module</strong></td><td>{html.escape(workflow.module)}</td></tr>
      <tr><td><strong>Version</strong></td><td>v{version.version_number} ({html.escape(version.status)})</td><td><strong>Generated At</strong></td><td>{generated_at}</td></tr>
      <tr><td><strong>Approved By</strong></td><td>{html.escape(approver.full_name if approver else 'Pending Approval')}</td><td><strong>Schema Version</strong></td><td>{html.escape(version.schema_version)}</td></tr>
    </table>
  </div>

  <h2>Table of Contents</h2>
  <ol>{toc_items}</ol>

  <h2>Workflow Diagram</h2>
  <div>{svg_diagram}</div>

  <h2>Numbered Workflow Steps</h2>
  {''.join(step_blocks)}

  <h2>Review &amp; Approval History</h2>
  <ul>{review_html or '<li>No review records logged yet.</li>'}</ul>
</body>
</html>"""


def build_workflow_json_bytes(db: Session, version: WorkflowVersion) -> bytes:
    workflow = db.execute(select(Workflow).where(Workflow.id == version.workflow_id)).scalar_one()
    steps = (
        db.execute(
            select(WorkflowStep)
            .where(WorkflowStep.version_id == version.id)
            .order_by(WorkflowStep.sequence_number.asc())
        )
        .scalars()
        .all()
    )
    edges = db.execute(select(WorkflowEdge).where(WorkflowEdge.version_id == version.id)).scalars().all()
    evidence_rows = db.execute(select(EvidenceLink).where(EvidenceLink.version_id == version.id)).scalars().all()
    ev_by_step: dict[UUID, list[str]] = {}
    for ev in evidence_rows:
        ev_by_step.setdefault(ev.step_id, []).append(f"{ev.evidence_type}:{ev.target_id or ev.id}")
    step_key_map = {s.id: s.step_key for s in steps}

    doc = {
        "schema_version": version.schema_version,
        "journey_name": workflow.name,
        "module": workflow.module,
        "summary": workflow.summary,
        "version_number": version.version_number,
        "status": version.status,
        "steps": [
            {
                "step_key": s.step_key,
                "sequence_number": s.sequence_number,
                "node_type": s.node_type,
                "title": s.title,
                "actor": s.actor,
                "action": s.action,
                "observed_result": s.observed_result,
                "expected_result": s.expected_result,
                "business_rules": s.business_rules or [],
                "preconditions": s.preconditions or [],
                "postconditions": s.postconditions or [],
                "evidence_refs": ev_by_step.get(s.id, []),
                "unknowns": s.unknowns or [],
                "confidence": s.confidence,
                "review_status": s.review_status,
            }
            for s in steps
        ],
        "edges": [
            {
                "source_step_key": step_key_map.get(e.source_step_id, str(e.source_step_id)),
                "target_step_key": step_key_map.get(e.target_step_id, str(e.target_step_id)),
                "edge_type": e.edge_type,
                "label": e.label,
                "condition_expression": e.condition_expression,
            }
            for e in edges
        ],
    }
    return json.dumps(doc, indent=2, ensure_ascii=False).encode("utf-8")


def build_workflow_markdown_bytes(db: Session, version: WorkflowVersion) -> bytes:
    workflow = db.execute(select(Workflow).where(Workflow.id == version.workflow_id)).scalar_one()
    steps = (
        db.execute(
            select(WorkflowStep)
            .where(WorkflowStep.version_id == version.id)
            .order_by(WorkflowStep.sequence_number.asc())
        )
        .scalars()
        .all()
    )
    lines = [
        f"# {workflow.name} (v{version.version_number} — {version.status})",
        "",
        f"- **Module:** {workflow.module}",
        f"- **Summary:** {workflow.summary or 'Application Workflow Documentation'}",
        "",
        "## Steps",
        "",
    ]
    for s in steps:
        lines.extend(
            [
                f"### {s.sequence_number}. {s.title} (`{s.node_type}`)",
                f"- **Actor:** {s.actor or 'Unspecified'}",
                f"- **Action:** {s.action}",
                f"- **Observed Result:** {s.observed_result or 'Not recorded'}",
                f"- **Expected Result:** {s.expected_result or 'Unknown / Not explicitly specified'}",
                f"- **Business Rules:** {', '.join(s.business_rules) if s.business_rules else 'None'}",
                "",
            ]
        )
    return "\n".join(lines).encode("utf-8")


def build_workflow_csv_bytes(db: Session, version: WorkflowVersion) -> bytes:
    steps = (
        db.execute(
            select(WorkflowStep)
            .where(WorkflowStep.version_id == version.id)
            .order_by(WorkflowStep.sequence_number.asc())
        )
        .scalars()
        .all()
    )
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "Sequence",
            "Step Key",
            "Node Type",
            "Title",
            "Actor",
            "Action",
            "Observed Result",
            "Expected Result",
            "Business Rules",
            "Preconditions",
            "Postconditions",
            "Review Status",
        ]
    )
    for s in steps:
        writer.writerow(
            [
                s.sequence_number,
                s.step_key,
                s.node_type,
                s.title,
                s.actor or "",
                s.action,
                s.observed_result or "",
                s.expected_result or "",
                " | ".join(s.business_rules or []),
                " | ".join(s.preconditions or []),
                " | ".join(s.postconditions or []),
                s.review_status,
            ]
        )
    return buf.getvalue().encode("utf-8")


def execute_pdf_export(db: Session, export_id: UUID) -> Export:
    set_rls_org_context(db, None, bypass=True)
    export = db.execute(select(Export).where(Export.id == export_id)).scalar_one()
    set_rls_org_context(db, export.organization_id, bypass=False)

    try:
        export.status = "running"
        db.commit()

        version = db.execute(select(WorkflowVersion).where(WorkflowVersion.id == export.version_id)).scalar_one()
        workflow = db.execute(select(Workflow).where(Workflow.id == version.workflow_id)).scalar_one()

        fmt = (export.format or "pdf").lower()
        if fmt == "json":
            out_bytes = build_workflow_json_bytes(db, version)
            ext, mime = "json", "application/json"
        elif fmt == "markdown":
            out_bytes = build_workflow_markdown_bytes(db, version)
            ext, mime = "md", "text/markdown; charset=utf-8"
        elif fmt == "csv":
            out_bytes = build_workflow_csv_bytes(db, version)
            ext, mime = "csv", "text/csv; charset=utf-8"
        else:
            html_doc = build_workflow_html(db, version)
            with sync_playwright() as p:
                browser = p.chromium.launch(headless=True)
                page = browser.new_page()
                page.set_content(html_doc, wait_until="load")
                out_bytes = page.pdf(
                    format="A4",
                    print_background=True,
                    display_header_footer=True,
                    header_template=f'<div style="font-size:9px;color:#64748B;width:100%;padding:0 24px;">{html.escape(workflow.name)} — v{version.version_number}</div>',
                    footer_template='<div style="font-size:9px;color:#64748B;width:100%;padding:0 24px;text-align:right;">Page <span class="pageNumber"></span> of <span class="totalPages"></span></div>',
                    margin={"top": "48px", "bottom": "48px", "left": "28px", "right": "28px"},
                )
                browser.close()
            ext, mime = "pdf", "application/pdf"

        key = build_storage_key(
            organization_id=str(export.organization_id),
            project_id=str(workflow.project_id),
            session_id=str(workflow.id),
            asset_type="exports",
            asset_id=str(export.id),
            filename=f"journey-v{version.version_number}.{ext}",
        )
        storage = get_storage_backend()
        storage.put_bytes(key, out_bytes, mime)

        export.storage_key = key
        export.file_size_bytes = len(out_bytes)
        export.status = "completed"
        export.completed_at = utcnow()
        export.error_message = None
        db.commit()
        return export
    except Exception as exc:
        export.status = "failed"
        export.error_message = str(exc)
        db.commit()
        return export
