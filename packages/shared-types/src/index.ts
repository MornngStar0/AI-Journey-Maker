export type OrgRole =
  | "owner"
  | "admin"
  | "ba"
  | "scrum_master"
  | "qa_lead"
  | "tester"
  | "reviewer"
  | "viewer";

export type CaptureSessionStatus =
  | "draft"
  | "active"
  | "completing"
  | "processing"
  | "completed"
  | "failed";

export type WorkflowVersionStatus =
  | "draft"
  | "in_review"
  | "changes_requested"
  | "approved"
  | "rejected";

export type ProcessingJobStatus =
  | "queued"
  | "running"
  | "completed"
  | "failed"
  | "cancelled";

export type PipelineStageName =
  | "upload_validation"
  | "audio_extraction"
  | "transcription"
  | "keyframe_extraction"
  | "ocr"
  | "visual_analysis"
  | "event_normalization"
  | "timeline_synchronization"
  | "ai_workflow_extraction"
  | "evidence_validation";
