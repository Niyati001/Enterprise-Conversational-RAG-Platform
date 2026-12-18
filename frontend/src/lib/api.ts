const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

/**
 * Extract a readable error message from a FastAPI error response.
 * FastAPI validation errors (422) return { detail: ValidationError[] } where each
 * ValidationError has { loc, msg, type }. Other errors may return { detail: string }.
 */
function extractErrorMessage(errorData: unknown): string {
  if (!errorData || typeof errorData !== "object") {
    return "Unknown error";
  }

  const data = errorData as Record<string, unknown>;

  // FastAPI validation error: { detail: ValidationError[] }
  if (Array.isArray(data.detail)) {
    return data.detail
      .map((err: unknown) => {
        if (err && typeof err === "object" && "msg" in err) {
          const e = err as Record<string, unknown>;
          const loc = Array.isArray(e.loc) ? e.loc.join(".") : "";
          return loc ? `${loc}: ${e.msg}` : String(e.msg);
        }
        return String(err);
      })
      .join("; ");
  }

  // FastAPI HTTPException: { detail: string }
  if (typeof data.detail === "string") {
    return data.detail;
  }

  // Fallback
  return "Request failed";
}

export type SearchMode = "fts" | "vector" | "hybrid";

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

export async function checkHealth(): Promise<HealthResponse> {
  const res = await fetch(`${API_URL}/health`, {
    method: "GET",
    headers: { "Content-Type": "application/json" },
  });
  if (!res.ok) {
    const error = await res.json().catch(() => ({}));
    throw new Error(extractErrorMessage(error));
  }
  return res.json();
}

export async function searchChunks(params: {
  tenant_id: string;
  q: string;
  limit?: number;
  offset?: number;
  doc_type?: string | null;
  version_id?: string | null;
  mode?: SearchMode;
}): Promise<SearchResponse> {
  const searchParams = new URLSearchParams();
  searchParams.set("tenant_id", params.tenant_id);
  searchParams.set("q", params.q);
  if (params.limit) searchParams.set("limit", params.limit.toString());
  if (params.offset) searchParams.set("offset", params.offset.toString());
  if (params.doc_type) searchParams.set("doc_type", params.doc_type);
  if (params.version_id) searchParams.set("version_id", params.version_id);
  if (params.mode) searchParams.set("mode", params.mode);

  const res = await fetch(`${API_URL}/search?${searchParams.toString()}`, {
    method: "GET",
    headers: { "Content-Type": "application/json" },
  });
  if (!res.ok) {
    const error = await res.json().catch(() => ({}));
    throw new Error(extractErrorMessage(error));
  }
  return res.json();
}

export async function askQuestion(request: AskRequest): Promise<AskResponse> {
  const res = await fetch(`${API_URL}/ask`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ...request, stream: false }),
  });
  if (!res.ok) {
    const error = await res.json().catch(() => ({}));
    throw new Error(extractErrorMessage(error));
  }
  return res.json();
}

export type SSEEventType = "citations" | "token" | "done" | "error";

export interface SSEEvent {
  type: SSEEventType;
  data: unknown;
}

export function parseSSEStream(
  stream: ReadableStream<Uint8Array>,
  onEvent: (event: SSEEvent) => void
): Promise<void> {
  const reader = stream.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  return new Promise((resolve, reject) => {
    function process() {
      reader.read().then(({ done, value }) => {
        if (done) {
          resolve();
          return;
        }
        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split("\n");
        buffer = lines.pop() || "";

        for (const line of lines) {
          if (line.startsWith("event: ")) {
            const type = line.slice(7).trim() as SSEEventType;
            // Next line should be data:
          } else if (line.startsWith("data: ")) {
            const dataStr = line.slice(6).trim();
            try {
              const data = JSON.parse(dataStr);
              // We need to track the last event type
              // For simplicity, we'll parse the event from the buffer
            } catch {
              // Ignore parse errors
            }
          }
        }
        process();
      }).catch(reject);
    }
    process();
  });
}

export async function* streamAskQuestion(
  request: AskRequest
): AsyncGenerator<SSEEvent, void, unknown> {
  const res = await fetch(`${API_URL}/ask/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ ...request, stream: true }),
  });

  if (!res.ok) {
    const error = await res.json().catch(() => ({}));
    throw new Error(extractErrorMessage(error));
  }

  if (!res.body) {
    throw new Error("No response body");
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let currentEventType: SSEEventType | null = null;

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split("\n");
    buffer = lines.pop() || "";

    for (const line of lines) {
      const trimmed = line.trim();
      if (trimmed.startsWith("event: ")) {
        currentEventType = trimmed.slice(7).trim() as SSEEventType;
      } else if (trimmed.startsWith("data: ") && currentEventType) {
        const dataStr = trimmed.slice(6).trim();
        try {
          const data = JSON.parse(dataStr);
          yield { type: currentEventType, data };
        } catch {
          // Ignore parse errors
        }
        currentEventType = null;
      }
    }
  }
}

// ============================================================================
// Impact Analysis API
// ============================================================================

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

export interface RegulatoryChangeListResponse {
  items: RegulatoryChange[];
  total: number;
  page: number;
  page_size: number;
}

export interface CreateRegulatoryChangeRequest {
  amendment_id: string;
  source_url?: string;
  source_document_id?: string;
  version_from: string;
  version_to: string;
  effective_date: string;
  title: string;
  description?: string;
  affected_clauses?: AffectedClause[];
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

export interface ImpactFindingListResponse {
  items: ImpactFinding[];
  total: number;
  page: number;
  page_size: number;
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

export interface AuditEventListResponse {
  items: AuditEvent[];
  total: number;
  page: number;
  page_size: number;
}

export interface ImpactAnalyzeRequest {
  regulatory_change_id: string;
  search_mode?: "hybrid" | "fts" | "vector";
  top_k?: number;
  confidence_threshold?: number;
  force_reanalyze?: boolean;
}

export interface ImpactAnalyzeResponse {
  regulatory_change_id: string;
  status: ChangeStatus;
  findings_created: number;
  processing_time_ms: number;
  message: string;
}

export interface ReviewActionRequest {
  action: "confirm" | "dismiss";
  review_notes?: string;
  actor_name?: string;
}

export interface ReviewActionResponse {
  finding_id: string;
  status: ImpactStatus;
  message: string;
  audit_event_id: string;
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

// --- API Functions ---

export async function createRegulatoryChange(
  request: CreateRegulatoryChangeRequest
): Promise<RegulatoryChange> {
  const res = await fetch(`${API_URL}/impact/changes`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(request),
  });
  if (!res.ok) {
    const error = await res.json().catch(() => ({}));
    throw new Error(extractErrorMessage(error));
  }
  return res.json();
}

export async function listRegulatoryChanges(params: {
  tenant_id: string;
  status?: ChangeStatus;
  page?: number;
  page_size?: number;
}): Promise<RegulatoryChangeListResponse> {
  const searchParams = new URLSearchParams();
  searchParams.set("tenant_id", params.tenant_id);
  if (params.status) searchParams.set("status", params.status);
  if (params.page) searchParams.set("page", params.page.toString());
  if (params.page_size) searchParams.set("page_size", params.page_size.toString());

  const res = await fetch(`${API_URL}/impact/changes?${searchParams.toString()}`, {
    method: "GET",
    headers: { "Content-Type": "application/json" },
  });
  if (!res.ok) {
    const error = await res.json().catch(() => ({}));
    throw new Error(extractErrorMessage(error));
  }
  return res.json();
}

export async function getRegulatoryChange(
  tenant_id: string,
  change_id: string
): Promise<RegulatoryChange> {
  const res = await fetch(`${API_URL}/impact/changes/${change_id}?tenant_id=${tenant_id}`, {
    method: "GET",
    headers: { "Content-Type": "application/json" },
  });
  if (!res.ok) {
    const error = await res.json().catch(() => ({}));
    throw new Error(extractErrorMessage(error));
  }
  return res.json();
}

export async function analyzeImpact(
  request: ImpactAnalyzeRequest,
  tenantId: string
): Promise<ImpactAnalyzeResponse> {
  const searchParams = new URLSearchParams();
  searchParams.set("tenant_id", tenantId);

  const res = await fetch(`${API_URL}/impact/analyze?${searchParams.toString()}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(request),
  });
  if (!res.ok) {
    const error = await res.json().catch(() => ({}));
    throw new Error(extractErrorMessage(error));
  }
  return res.json();
}

export async function listImpactFindings(params: {
  tenant_id: string;
  regulatory_change_id?: string;
  status?: ImpactStatus;
  confidence?: ConfidenceLevel;
  page?: number;
  page_size?: number;
}): Promise<ImpactFindingListResponse> {
  const searchParams = new URLSearchParams();
  searchParams.set("tenant_id", params.tenant_id);
  if (params.regulatory_change_id) searchParams.set("regulatory_change_id", params.regulatory_change_id);
  if (params.status) searchParams.set("status", params.status);
  if (params.confidence) searchParams.set("confidence", params.confidence);
  if (params.page) searchParams.set("page", params.page.toString());
  if (params.page_size) searchParams.set("page_size", params.page_size.toString());

  const res = await fetch(`${API_URL}/impact/findings?${searchParams.toString()}`, {
    method: "GET",
    headers: { "Content-Type": "application/json" },
  });
  if (!res.ok) {
    const error = await res.json().catch(() => ({}));
    throw new Error(extractErrorMessage(error));
  }
  return res.json();
}

export async function reviewFinding(
  tenant_id: string,
  finding_id: string,
  request: ReviewActionRequest
): Promise<ReviewActionResponse> {
  const res = await fetch(`${API_URL}/impact/findings/${finding_id}/review`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(request),
  });
  if (!res.ok) {
    const error = await res.json().catch(() => ({}));
    throw new Error(extractErrorMessage(error));
  }
  return res.json();
}

export async function getClauseDiff(
  tenant_id: string,
  change_id: string,
  clause_id: string
): Promise<ClauseDiffResponse> {
  const res = await fetch(`${API_URL}/impact/changes/${change_id}/clauses/${clause_id}/diff?tenant_id=${tenant_id}`, {
    method: "GET",
    headers: { "Content-Type": "application/json" },
  });
  if (!res.ok) {
    const error = await res.json().catch(() => ({}));
    throw new Error(extractErrorMessage(error));
  }
  return res.json();
}

export async function listAuditEvents(params: {
  tenant_id: string;
  regulatory_change_id?: string;
  impact_finding_id?: string;
  page?: number;
  page_size?: number;
}): Promise<AuditEventListResponse> {
  const searchParams = new URLSearchParams();
  searchParams.set("tenant_id", params.tenant_id);
  if (params.regulatory_change_id) searchParams.set("regulatory_change_id", params.regulatory_change_id);
  if (params.impact_finding_id) searchParams.set("impact_finding_id", params.impact_finding_id);
  if (params.page) searchParams.set("page", params.page.toString());
  if (params.page_size) searchParams.set("page_size", params.page_size.toString());

  const res = await fetch(`${API_URL}/impact/audit?${searchParams.toString()}`, {
    method: "GET",
    headers: { "Content-Type": "application/json" },
  });
  if (!res.ok) {
    const error = await res.json().catch(() => ({}));
    throw new Error(extractErrorMessage(error));
  }
  return res.json();
}