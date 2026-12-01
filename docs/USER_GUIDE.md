# User Guide — AI Journey Maker

## Getting Started (Business Analysts & QA Teams)

1. **Create Workspace & Project:** Sign up, create your organization, and add your application project along with environments (`Development`, `QA`, `Staging`, `Production`).
2. **Start a Capture Session:** Open **Capture Center**, pick your project/environment, confirm the recording consent notice, and register your capture sources (Chrome Extension, Meeting Recording/Transcript upload, Desktop/Mobile client).
3. **Capture & Upload:**
   - Use the **AI Journey Maker Chrome Extension** during live walkthroughs—a visible badge confirms when capture is active. Passwords and tokens are automatically masked.
   - Upload KT meeting recordings (`MP4`, `WebM`, `MP3`, `WAV`) or transcripts (`VTT`, `SRT`, `TXT`).
4. **Monitor Processing:** Track each stage in the **Processing Center** (Transcription -> Keyframes -> OCR -> Sync -> AI Extraction -> Validation). Retry safely if any stage fails.
5. **Review & Refine in Journey Builder:** Inspect generated steps, `observed_result` vs `expected_result`, `unknown` flags, and linked evidence screenshots/transcript quotes. Add business rules or branch edges.
6. **Approve & Share with QA:** QA Lead approves the draft to publish an immutable version. QA Testers follow the **Interactive Journey Viewer** or export a **PDF**.
