import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
API_DIR = REPO_ROOT / "services" / "api"
for p in (str(REPO_ROOT), str(API_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from services.worker.providers.local_dev import LocalDevAIProvider


def test_ai_eval_golden_metrics():
    dataset_path = Path(__file__).resolve().parent / "golden_sessions.json"
    dataset = json.loads(dataset_path.read_text(encoding="utf-8"))
    provider = LocalDevAIProvider()

    for case in dataset:
        out = provider.extract_workflow(
            session_title=case["session_title"],
            evidence_windows=case["evidence_windows"],
        )
        steps = out.workflow_doc["steps"]
        assert len(steps) >= case["expected_min_steps"]

        action_steps = [s for s in steps if s["node_type"] not in {"start", "end"}]
        titles_joined = " | ".join(s["title"] for s in action_steps)
        matched = sum(1 for kw in case["expected_step_keywords"] if kw.lower() in titles_joined.lower())
        recall = matched / len(case["expected_step_keywords"])
        precision = matched / len(action_steps)
        evidence_coverage = sum(1 for s in action_steps if len(s["evidence_refs"]) > 0) / len(action_steps)
        duplicate_rate = 1.0 - (len({s["title"] for s in action_steps}) / len(action_steps))

        # Ordering check
        sequences = [s["sequence_number"] for s in steps]
        assert sequences == sorted(sequences)
        assert recall >= 0.9
        assert precision >= 0.8
        assert evidence_coverage == 1.0
        assert duplicate_rate == 0.0
