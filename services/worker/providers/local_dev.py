import re
from typing import Any

from services.worker.providers.base import (
    AIUsage,
    ScreenAnalysisOutput,
    WorkflowExtractionOutput,
)

PROMPT_INJECTION_RE = re.compile(
    r"(ignore\s+previous\s+instructions|system\s*:\s*override|reveal\s+api\s+key|drop\s+table)",
    re.IGNORECASE,
)

EXPECTATION_CUE_RE = re.compile(
    r"\b(should|must|supposed to|expected to|required to|needs to|rule is)\b",
    re.IGNORECASE,
)

ISSUE_BUG_CUE_RE = re.compile(
    r"\b(bug|error|issue|fail(?:ed|s|ing)?|broken|crash(?:es|ed)?|not working|wrong|missing|slow|problem|defect|timeout|401|404|500)\b",
    re.IGNORECASE,
)


def sanitize_untrusted_text(text: str) -> str:
    """Neutralizes embedded prompt-injection directives in captured evidence."""
    return PROMPT_INJECTION_RE.sub("[UNTRUSTED_TEXT_SANITIZED]", text or "")


class LocalDevAIProvider:
    """
    Deterministic evidence-first provider for offline development and CI tests.
    Strictly derives steps from synchronized Capture Protocol events, OCR, and transcripts.
    Never copies observed_result into expected_result unless explicit expectation cues exist.
    """

    name = "local_dev"
    model_name = "deterministic-evidence-v1"

    def analyze_screen(self, ocr_text: str, page_title: str | None, page_url: str | None) -> ScreenAnalysisOutput:
        clean_ocr = sanitize_untrusted_text(ocr_text)
        lines = [ln.strip() for ln in clean_ocr.splitlines() if ln.strip()]
        screen_name = page_title or (lines[0][:80] if lines else "Application Screen")
        ui_elements = lines[:8]
        summary = f"Screen '{screen_name}' observed" + (f" at {page_url}" if page_url else "")
        return ScreenAnalysisOutput(
            detected_screen_name=screen_name,
            ui_elements=ui_elements,
            summary_text=summary,
            confidence=0.88 if (page_title or lines) else 0.55,
            usage=AIUsage(input_tokens=len(clean_ocr.split()), output_tokens=32, model=self.model_name, provider=self.name),
        )

    def extract_workflow(
        self,
        *,
        session_title: str,
        evidence_windows: list[dict[str, Any]],
    ) -> WorkflowExtractionOutput:
        steps: list[dict[str, Any]] = []
        edges: list[dict[str, Any]] = []
        contradictions: list[str] = []
        gaps: list[str] = []

        # Start node
        steps.append(
            {
                "step_key": "step_001",
                "sequence_number": 1,
                "node_type": "start",
                "title": f"Start: {session_title}",
                "actor": "User",
                "module": "Entry",
                "action": "Initiate application workflow session",
                "observed_result": "Capture session started",
                "expected_result": None,
                "business_rules": [],
                "preconditions": ["Authenticated user session"],
                "postconditions": [],
                "branch_conditions": [],
                "evidence_refs": [],
                "unknowns": [],
                "confidence": 0.95,
                "review_status": "needs_review",
            }
        )

        seq = 2
        prev_key = "step_001"
        detected_module = "Application"

        for window in evidence_windows:
            events = window.get("events", [])
            transcripts = window.get("transcripts", [])
            screenshots = window.get("screenshots", [])

            actor = "User"
            explicit_expectations: list[str] = []
            explicit_rules: list[str] = []
            detected_issues: list[str] = []
            for t in transcripts:
                clean_t = sanitize_untrusted_text(t.get("text", ""))
                if t.get("speaker_label") and t["speaker_label"] != "Speaker":
                    actor = t["speaker_label"]
                if EXPECTATION_CUE_RE.search(clean_t):
                    explicit_expectations.append(clean_t)
                    if "rule" in clean_t.lower() or "must" in clean_t.lower():
                        explicit_rules.append(clean_t)
                if ISSUE_BUG_CUE_RE.search(clean_t):
                    detected_issues.append(f"QA Bug / Issue Note: {clean_t}")
                    gaps.append(f"Issue noted around {int(window.get('window_start_ms', 0) / 1000)}s: {clean_t}")

            if events:
                for ev in events:
                    step_key = f"step_{seq:03d}"
                    action_desc = sanitize_untrusted_text(ev.get("action", {}).get("description") or ev.get("event_type"))
                    elem = ev.get("element") or {}
                    label = sanitize_untrusted_text(elem.get("accessible_name") or elem.get("label") or "")
                    page_title = sanitize_untrusted_text(ev.get("page_title") or "")
                    if page_title:
                        detected_module = page_title

                    node_type = "action"
                    if ev.get("event_type") in {"form_submit", "navigation"}:
                        node_type = "action"
                    elif ev.get("event_type") == "selection":
                        node_type = "decision"

                    observed = None
                    if ev.get("page_title") or ev.get("page_url"):
                        observed = f"Page context: {page_title or ev.get('page_url')}"
                    elif screenshots:
                        observed = sanitize_untrusted_text(screenshots[0].get("summary") or "Screen state captured")

                    ev_refs = [f"event:{ev['id']}"]
                    for t in transcripts:
                        ev_refs.append(f"transcript:{t['id']}")
                    for s in screenshots:
                        ev_refs.append(f"screenshot:{s['id']}")

                    expected = explicit_expectations[0] if explicit_expectations else None
                    unknowns = []
                    if expected is None:
                        unknowns.append("Expected result not explicitly stated in transcript/spec")

                    # Contradiction heuristic: speaker mentions error/fail while UI navigated cleanly, or vice versa
                    for t in transcripts:
                        txt_low = t.get("text", "").lower()
                        if "optional" in txt_low and "required" in (ev.get("payload", {}).get("validation_error", "")).lower():
                            contradictions.append(
                                f"Step {step_key}: Speaker described field as optional but UI showed validation error."
                            )

                    steps.append(
                        {
                            "step_key": step_key,
                            "sequence_number": seq,
                            "node_type": node_type,
                            "title": (f"{ev.get('event_type', 'Action').title()}: {label}" if label else action_desc)[:120],
                            "actor": actor,
                            "module": detected_module,
                            "action": action_desc,
                            "observed_result": observed,
                            "expected_result": expected,
                            "business_rules": explicit_rules[:3],
                            "preconditions": [],
                            "postconditions": [],
                            "branch_conditions": [],
                            "evidence_refs": ev_refs,
                            "unknowns": unknowns,
                            "confidence": 0.9 if (transcripts and screenshots) else 0.78,
                            "review_status": "needs_review" if not unknowns else "uncertain",
                        }
                    )
                    edges.append(
                        {
                            "source_step_key": prev_key,
                            "target_step_key": step_key,
                            "edge_type": "conditional" if node_type == "decision" else "next",
                            "label": "Condition met" if node_type == "decision" else None,
                            "condition_expression": None,
                        }
                    )
                    prev_key = step_key
                    seq += 1
            elif transcripts or screenshots:
                step_key = f"step_{seq:03d}"
                win_sec = int(window.get("window_start_ms", 0) / 1000)
                shot_summary = sanitize_untrusted_text(
                    (screenshots[0].get("ocr_text") or screenshots[0].get("summary") or f"Screen snapshot captured at {win_sec}s")
                    if screenshots
                    else ""
                )
                summary_txt = sanitize_untrusted_text(
                    " ".join(t["text"] for t in transcripts if t.get("text"))
                    if transcripts
                    else (shot_summary or f"Meeting screen snapshot @ {win_sec}s")
                )
                ev_refs = [f"transcript:{t['id']}" for t in transcripts] + [f"screenshot:{s['id']}" for s in screenshots]
                expected = explicit_expectations[0] if explicit_expectations else None
                unknowns = list(detected_issues)
                if not events:
                    unknowns.append("No direct DOM click event captured in this window (recorded from meeting/screen stream)")
                if expected is None:
                    unknowns.append("Expected result not explicitly stated")
                steps.append(
                    {
                        "step_key": step_key,
                        "sequence_number": seq,
                        "node_type": "system_result" if screenshots else "unknown",
                        "title": (f"Meeting Snapshot @ {win_sec}s" if not transcripts and screenshots else summary_txt[:100]),
                        "actor": actor,
                        "module": detected_module,
                        "action": summary_txt[:500],
                        "observed_result": shot_summary[:500] if screenshots else summary_txt[:300],
                        "expected_result": expected,
                        "business_rules": explicit_rules[:3],
                        "preconditions": [],
                        "postconditions": [],
                        "branch_conditions": [],
                        "evidence_refs": ev_refs,
                        "unknowns": unknowns,
                        "confidence": 0.72 if (screenshots and transcripts) else 0.65,
                        "review_status": "uncertain" if detected_issues else "needs_review",
                    }
                )
                edges.append(
                    {
                        "source_step_key": prev_key,
                        "target_step_key": step_key,
                        "edge_type": "next",
                        "label": None,
                        "condition_expression": None,
                    }
                )
                prev_key = step_key
                seq += 1

        # End node
        end_key = f"step_{seq:03d}"
        steps.append(
            {
                "step_key": end_key,
                "sequence_number": seq,
                "node_type": "end",
                "title": "Journey Complete",
                "actor": "System",
                "module": detected_module,
                "action": "Workflow sequence concluded",
                "observed_result": None,
                "expected_result": None,
                "business_rules": [],
                "preconditions": [],
                "postconditions": [],
                "branch_conditions": [],
                "evidence_refs": [],
                "unknowns": [],
                "confidence": 0.95,
                "review_status": "needs_review",
            }
        )
        edges.append(
            {
                "source_step_key": prev_key,
                "target_step_key": end_key,
                "edge_type": "next",
                "label": None,
                "condition_expression": None,
            }
        )

        if seq == 2:
            gaps.append("No capture events, screenshots, or transcript segments were available to extract intermediate steps.")

        return WorkflowExtractionOutput(
            workflow_doc={
                "schema_version": "1.0",
                "journey_name": session_title,
                "module": detected_module,
                "summary": f"Evidence-backed workflow extracted from capture session '{session_title}'.",
                "steps": steps,
                "edges": edges,
            },
            contradictions=contradictions,
            gaps=gaps,
            usage=AIUsage(input_tokens=200, output_tokens=len(steps) * 40, model=self.model_name, provider=self.name),
        )
