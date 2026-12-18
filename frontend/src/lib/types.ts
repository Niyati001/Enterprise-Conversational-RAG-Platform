export type ViewMode = "ask" | "search" | "impact-review";

export type SearchMode = "fts" | "vector" | "hybrid";

export type ChangeStatus = "pending" | "processing" | "completed" | "failed";

export type ImpactStatus = "pending" | "confirmed" | "dismissed" | "partially-dismissed";

export type ConfidenceLevel = "high" | "medium" | "low";

export type AuditAction =
  | "confirmed"
  | "dismissed"
  | "diff-generated"
  | "analysis-started"
  | "analysis-completed"
  | "analysis-failed";

export interface RegulatoryChange {
  id: string;
  tenant_id: string;
  amendment_id: string;
  source_url: string | null;
  source_document_id: string | null;
  version_from: string;
  version_to: string;
  effective_date: string;
  title: string;
  description: string | null;
  status: ChangeStatus;
  affected_clauses: AffectedClause[];
  error_message: string | null;
  processing_started_at: string | null;
  processing_completed_at: string | null;
  created_at: string;
  updated_at: string;
  affected_clause_count: number;
}

export interface AffectedClause {
  id: string;
  clause_ref: string;
  clause_title: string;
  change_type: "added" | "removed" | "modified";
  old_text: string;
  new_text: string;
  status: ImpactStatus;
  confidence: ConfidenceLevel;
  confidence_score: number;
  impacted_policies: ImpactedPolicy[];
}

export interface ImpactedPolicy {
  id: string;
  policy_title: string;
  clause_path: string;
  rationale: string;
  confidence: ConfidenceLevel;
  confidence_score: number;
  status: ImpactStatus;
}

export interface ImpactFinding {
  id: string;
  tenant_id: string;
  regulatory_change_id: string;
  regulatory_clause_ref: string;
  regulatory_clause_title: string;
  regulatory_change_type: string;
  regulatory_old_text: string;
  regulatory_new_text: string;
  policy_document_id: string;
  policy_clause_id: string | null;
  policy_title: string;
  policy_clause_path: string;
  policy_clause_text: string;
  rationale: string;
  confidence: ConfidenceLevel;
  confidence_score: number;
  status: ImpactStatus;
  matched_chunk_ids: string[];
  search_mode: string;
  search_scores: Record<string, number>;
  reviewed_by: string | null;
  reviewed_at: string | null;
  review_notes: string | null;
  created_at: string;
  updated_at: string;
}

export interface AuditEvent {
  id: string;
  tenant_id: string;
  regulatory_change_id: string;
  impact_finding_id: string | null;
  actor_id: string | null;
  actor_name: string;
  action: AuditAction;
  target_type: string;
  target_id: string;
  target_ref: string;
  details: string;
  version_from: string | null;
  version_to: string | null;
  metadata: Record<string, unknown>;
  timestamp: string;
}

export interface DiffLine {
  type: "added" | "removed" | "unchanged";
  content: string;
  line_number: number;
}

export interface ClauseDiffResponse {
  regulatory_change_id: string;
  clause_id: string;
  old_text: string;
  new_text: string;
  diff_lines: DiffLine[];
  version_from: string;
  version_to: string;
}

export interface SearchResult {
  chunk_id: string;
  version_id: string;
  document_id: string;
  title: string;
  doc_type: string;
  clause_path: string;
  snippet: string;
  score: number;
  text: string;
}

export interface SearchResponse {
  results: SearchResult[];
  total: number;
  limit: number;
  offset: number;
}

export interface Citation {
  index: number;
  chunk_id: string;
  version_id: string;
  document_id: string;
  title: string;
  clause_path: string;
  snippet: string;
  score: number;
}

export interface AskRequest {
  tenant_id: string;
  question: string;
  limit?: number;
  mode?: SearchMode;
  doc_type?: string | null;
  version_id?: string | null;
  stream?: boolean;
}

export interface AskResponse {
  answer: string;
  citations: Citation[];
  insufficient_evidence: boolean;
}

export interface HealthResponse {
  status: string;
}

export type SSEEventType = "citations" | "token" | "done" | "error";

export interface SSEEvent {
  type: SSEEventType;
  data: unknown;
}