# ADR-003: Evidence-First Multimodal AI Pipeline

- **Status:** Accepted
- **Context:** Generic LLM summarization invents plausible-sounding steps, conflates observed UI behavior with expected business rules, and hallucinates references.
- **Decision:** Separate deterministic extraction (STT, keyframes, OCR, event normalization, timeline sync) from LLM reasoning; isolate untrusted evidence in prompts; separate `observed_result` from `expected_result` (default `null`); validate all output via Pydantic and resolve evidence IDs strictly against session records.
- **Consequences:** Higher trustworthiness for QA teams, explicit `unknown` and contradiction flags, and deterministic offline `local_dev` testability.
