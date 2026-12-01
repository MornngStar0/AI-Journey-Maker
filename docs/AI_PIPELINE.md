# Multimodal AI Pipeline & Timeline Synchronization — AI Journey Maker

## 1. Evidence-First Design Principles

AI Journey Maker never treats an LLM as an infallible source of truth. Instead:
1. **Deterministic Extraction First:** Media validation, audio normalization, Whisper transcription, keyframe extraction, perceptual-hash deduplication, OCR, and capture event normalization run before generative reasoning.
2. **Timeline Synchronization Engine:** Aligns heterogeneous device clocks using:
   - Explicit capture start markers.
   - User-triggered sync anchors.
   - Screen transition matching & visual similarity.
   - Multi-anchor linear interpolation for long-session clock drift (`session_time = source_time + source_offset`).
   - Preserves original timestamps, normalized timestamps, alignment method, and alignment confidence. Semantic similarity is never treated as proof of exact temporal alignment.
3. **Untrusted Input Isolation:** Transcripts, OCR text, and DOM labels are passed inside `<untrusted_evidence>` blocks with explicit system instructions forbidding execution of embedded instructions.
4. **No Hallucinated IDs or Expected Results:**
   - Every candidate evidence reference is mapped by the backend against an allowlist of actual `transcript_segments`, `screenshots`, and `capture_events` belonging to that `(organization_id, session_id)`.
   - `observed_result` captures what actually happened on screen/events.
   - `expected_result` remains `null` unless explicit specification/transcript/reviewer evidence states what *should* happen.

## 2. Pipeline Stages (Celery Queues)

| # | Stage | Queue | Output Artifact |
|---|---|---|---|
| 1 | Ingestion Validation | `ingestion` | Verified `media_assets` & `capture_events` |
| 2 | Audio Extraction | `media` | Normalized 16kHz mono WAV |
| 3 | Speech-to-Text & Diarization | `transcription` | `transcript_segments` with `start_ms`, `end_ms`, `speaker_label` |
| 4 | Keyframe Extraction & Dedup | `media` | `screenshots` with perceptual hash & timestamps |
| 5 | OCR | `vision` | `screenshots.ocr_text` |
| 6 | Visual UI Analysis | `vision` | `visual_analysis_results` |
| 7 | Event Normalization & Sync | `synchronization` | `sync_anchors` & `capture_events.normalized_time_ms` |
| 8 | Evidence Window Construction | `ai_workflow` | Time-aligned multimodal context windows |
| 9 | AI Extraction & Branching | `ai_workflow` | Structured Workflow v1.0 draft + `ai_metadata` |
| 10 | Evidence, Contradiction & Gap Validation | `ai_workflow` | `evidence_links`, `unknowns`, `validation_report` |

## 3. Versioned Prompt Modules (`services/worker/prompts/`)

1. `screen_analyzer` (`v1.0.0`)
2. `transcript_analyzer` (`v1.0.0`)
3. `event_interpreter` (`v1.0.0`)
4. `workflow_extractor` (`v1.0.0`)
5. `branch_detector` (`v1.0.0`)
6. `evidence_validator` (`v1.0.0`)
7. `contradiction_detector` (`v1.0.0`)
8. `gap_detector` (`v1.0.0`)

## 4. Provider Abstraction

Supported server-side providers configured via `AI_PROVIDER`:
- `openai` (`OPENAI_API_KEY`)
- `gemini` (`GEMINI_API_KEY`)
- `anthropic` (`ANTHROPIC_API_KEY`)
- `local_whisper` (`WHISPER_MODEL` / endpoint)
- `local_dev` — Deterministic heuristic + rule-based analyzer for offline development and CI testing without live API keys. Clearly labeled in `ai_metadata.provider = "local_dev"`.
