from dataclasses import dataclass, field
from typing import Any, Protocol


class AIProviderError(Exception):
    """Normalized AI provider error."""

    def __init__(self, provider: str, message: str, retryable: bool = True) -> None:
        super().__init__(message)
        self.provider = provider
        self.retryable = retryable


@dataclass
class AIUsage:
    input_tokens: int = 0
    output_tokens: int = 0
    model: str = "unknown"
    provider: str = "unknown"


@dataclass
class ScreenAnalysisOutput:
    detected_screen_name: str
    ui_elements: list[str]
    summary_text: str
    confidence: float
    usage: AIUsage = field(default_factory=AIUsage)


@dataclass
class WorkflowExtractionOutput:
    workflow_doc: dict[str, Any]
    contradictions: list[str]
    gaps: list[str]
    usage: AIUsage = field(default_factory=AIUsage)


class AIProvider(Protocol):
    name: str
    model_name: str

    def analyze_screen(self, ocr_text: str, page_title: str | None, page_url: str | None) -> ScreenAnalysisOutput: ...

    def extract_workflow(
        self,
        *,
        session_title: str,
        evidence_windows: list[dict[str, Any]],
    ) -> WorkflowExtractionOutput: ...
