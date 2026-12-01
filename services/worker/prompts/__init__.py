from pathlib import Path

PROMPTS_DIR = Path(__file__).resolve().parent
PROMPT_VERSIONS = {
    "screen_analyzer": "1.0.0",
    "transcript_analyzer": "1.0.0",
    "event_interpreter": "1.0.0",
    "workflow_extractor": "1.0.0",
    "branch_detector": "1.0.0",
    "evidence_validator": "1.0.0",
    "contradiction_detector": "1.0.0",
    "gap_detector": "1.0.0",
}


def load_prompt(name: str) -> tuple[str, str]:
    version = PROMPT_VERSIONS.get(name, "1.0.0")
    path = PROMPTS_DIR / f"{name}.v1.txt"
    if not path.exists():
        raise FileNotFoundError(f"Prompt template not found: {path}")
    return path.read_text(encoding="utf-8"), version
