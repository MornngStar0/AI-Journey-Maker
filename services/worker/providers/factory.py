import json
import time
from typing import Any

import httpx
from app.core.config import get_settings

from services.worker.prompts import load_prompt
from services.worker.providers.base import (
    AIProviderError,
    AIUsage,
    ScreenAnalysisOutput,
    WorkflowExtractionOutput,
)
from services.worker.providers.local_dev import (
    LocalDevAIProvider,
    sanitize_untrusted_text,
)


class HTTPJSONAIProvider:
    """
    Server-side provider adapter supporting OpenAI, Gemini, and Anthropic JSON APIs
    with timeouts, bounded retries, prompt versioning, and untrusted-evidence isolation.
    """

    def __init__(self, provider: str) -> None:
        settings = get_settings()
        self.name = provider
        self.timeout = settings.AI_TIMEOUT_SECONDS
        self.max_retries = settings.AI_MAX_RETRIES
        if provider == "openai":
            self.api_key = settings.OPENAI_API_KEY
            self.model_name = settings.OPENAI_MODEL
        elif provider == "gemini":
            self.api_key = settings.GEMINI_API_KEY
            self.model_name = settings.GEMINI_MODEL
        elif provider == "anthropic":
            self.api_key = settings.ANTHROPIC_API_KEY
            self.model_name = settings.ANTHROPIC_MODEL
        else:
            raise AIProviderError(provider, f"Unsupported AI provider: {provider}", retryable=False)

        if not self.api_key:
            raise AIProviderError(
                provider,
                f"API key for AI provider '{provider}' is not configured. Set AI_PROVIDER=local_dev for offline mode.",
                retryable=False,
            )

    def _post_json(self, system_prompt: str, user_payload: dict[str, Any]) -> tuple[dict[str, Any], AIUsage]:
        user_content = f"<untrusted_evidence>\n{json.dumps(user_payload, ensure_ascii=False)}\n</untrusted_evidence>"
        last_err: Exception | None = None

        for attempt in range(self.max_retries + 1):
            try:
                with httpx.Client(timeout=self.timeout) as client:
                    if self.name == "openai":
                        resp = client.post(
                            "https://api.openai.com/v1/chat/completions",
                            headers={"Authorization": f"Bearer {self.api_key}"},
                            json={
                                "model": self.model_name,
                                "response_format": {"type": "json_object"},
                                "messages": [
                                    {"role": "system", "content": system_prompt},
                                    {"role": "user", "content": user_content},
                                ],
                                "temperature": 0.1,
                            },
                        )
                        resp.raise_for_status()
                        data = resp.json()
                        raw_text = data["choices"][0]["message"]["content"]
                        u = data.get("usage", {})
                        return json.loads(raw_text), AIUsage(
                            input_tokens=int(u.get("prompt_tokens", 0)),
                            output_tokens=int(u.get("completion_tokens", 0)),
                            model=self.model_name,
                            provider=self.name,
                        )
                    if self.name == "gemini":
                        resp = client.post(
                            f"https://generativelanguage.googleapis.com/v1beta/models/{self.model_name}:generateContent",
                            params={"key": self.api_key},
                            json={
                                "system_instruction": {"parts": [{"text": system_prompt}]},
                                "contents": [{"parts": [{"text": user_content}]}],
                                "generationConfig": {"responseMimeType": "application/json", "temperature": 0.1},
                            },
                        )
                        resp.raise_for_status()
                        data = resp.json()
                        raw_text = data["candidates"][0]["content"]["parts"][0]["text"]
                        u = data.get("usageMetadata", {})
                        return json.loads(raw_text), AIUsage(
                            input_tokens=int(u.get("promptTokenCount", 0)),
                            output_tokens=int(u.get("candidatesTokenCount", 0)),
                            model=self.model_name,
                            provider=self.name,
                        )
                    if self.name == "anthropic":
                        resp = client.post(
                            "https://api.anthropic.com/v1/messages",
                            headers={
                                "x-api-key": self.api_key,
                                "anthropic-version": "2023-06-01",
                            },
                            json={
                                "model": self.model_name,
                                "max_tokens": 4096,
                                "system": system_prompt,
                                "messages": [{"role": "user", "content": user_content}],
                                "temperature": 0.1,
                            },
                        )
                        resp.raise_for_status()
                        data = resp.json()
                        raw_text = data["content"][0]["text"]
                        u = data.get("usage", {})
                        return json.loads(raw_text), AIUsage(
                            input_tokens=int(u.get("input_tokens", 0)),
                            output_tokens=int(u.get("output_tokens", 0)),
                            model=self.model_name,
                            provider=self.name,
                        )
            except (httpx.HTTPError, json.JSONDecodeError, KeyError, IndexError) as exc:
                last_err = exc
                if attempt < self.max_retries:
                    time.sleep(1.5 * (attempt + 1))

        raise AIProviderError(self.name, f"AI provider call failed: {last_err}", retryable=True)

    def analyze_screen(self, ocr_text: str, page_title: str | None, page_url: str | None) -> ScreenAnalysisOutput:
        prompt, _ = load_prompt("screen_analyzer")
        parsed, usage = self._post_json(
            prompt,
            {
                "ocr_text": sanitize_untrusted_text(ocr_text),
                "page_title": sanitize_untrusted_text(page_title or ""),
                "page_url": page_url,
            },
        )
        return ScreenAnalysisOutput(
            detected_screen_name=str(parsed.get("detected_screen_name", page_title or "Screen")),
            ui_elements=[str(x) for x in parsed.get("ui_elements", [])],
            summary_text=str(parsed.get("summary_text", "")),
            confidence=float(parsed.get("confidence", 0.7)),
            usage=usage,
        )

    def extract_workflow(
        self,
        *,
        session_title: str,
        evidence_windows: list[dict[str, Any]],
    ) -> WorkflowExtractionOutput:
        prompt, _ = load_prompt("workflow_extractor")
        parsed, usage = self._post_json(
            prompt,
            {
                "session_title": session_title,
                "evidence_windows": evidence_windows,
            },
        )
        return WorkflowExtractionOutput(
            workflow_doc=parsed,
            contradictions=[],
            gaps=[],
            usage=usage,
        )


def get_ai_provider() -> LocalDevAIProvider | HTTPJSONAIProvider:
    settings = get_settings()
    provider = settings.AI_PROVIDER.lower()
    if provider == "local_dev":
        return LocalDevAIProvider()
    return HTTPJSONAIProvider(provider)
