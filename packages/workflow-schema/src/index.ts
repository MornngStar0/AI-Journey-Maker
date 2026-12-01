export type WorkflowNodeType =
  | "start"
  | "action"
  | "decision"
  | "system_result"
  | "end"
  | "unknown";

export type WorkflowEdgeType =
  | "next"
  | "conditional"
  | "alternative"
  | "exception"
  | "failure";

export type StepReviewStatus =
  | "needs_review"
  | "approved"
  | "flagged"
  | "uncertain";

export interface WorkflowStepSchemaV1 {
  step_key: string;
  sequence_number: number;
  node_type: WorkflowNodeType;
  title: string;
  actor: string | null;
  module?: string | null;
  action: string;
  observed_result: string | null;
  expected_result: string | null;
  business_rules: string[];
  preconditions: string[];
  postconditions: string[];
  branch_conditions?: string[];
  evidence_refs: string[];
  unknowns: string[];
  confidence: number;
  review_status: StepReviewStatus;
}

export interface WorkflowEdgeSchemaV1 {
  source_step_key: string;
  target_step_key: string;
  edge_type: WorkflowEdgeType;
  label?: string | null;
  condition_expression?: string | null;
}

export interface WorkflowDocumentV1 {
  schema_version: "1.0";
  journey_name: string;
  module: string;
  summary: string;
  steps: WorkflowStepSchemaV1[];
  edges: WorkflowEdgeSchemaV1[];
}
