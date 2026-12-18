export type ViewMode = "ask" | "search" | "impact-review";

export type SearchMode = "fts" | "vector" | "hybrid";

export type ImpactStatus = "pending" | "confirmed" | "dismissed" | "partially-dismissed";

export type ConfidenceLevel = "high" | "medium" | "low";

export interface RegulatoryChange {
  id: string;
  amendmentId: string;
  title: string;
  description: string;
  effectiveDate: string;
  versionFrom: string;
  versionTo: string;
  status: ImpactStatus;
  affectedClauseCount: number;
  affectedClauses: AffectedClause[];
  createdAt: string;
  updatedAt: string;
}

export interface AffectedClause {
  id: string;
  clauseRef: string;
  clauseTitle: string;
  oldText: string;
  newText: string;
  changeType: "added" | "removed" | "modified";
  impactedPolicies: ImpactedPolicy[];
  status: ImpactStatus;
  confidence: ConfidenceLevel;
  confidenceScore: number;
  confirmedAt?: string;
  dismissedAt?: string;
  confirmedBy?: string;
}

export interface ImpactedPolicy {
  id: string;
  policyTitle: string;
  clausePath: string;
  rationale: string;
  confidence: ConfidenceLevel;
  confidenceScore: number;
  status: ImpactStatus;
}

export interface AuditEntry {
  id: string;
  timestamp: string;
  actor: string;
  action: "proposed" | "confirmed" | "dismissed" | "diff-generated";
  targetType: "clause" | "policy";
  targetId: string;
  targetRef: string;
  details: string;
  versionFrom?: string;
  versionTo?: string;
}

export interface DiffLine {
  type: "added" | "removed" | "unchanged";
  content: string;
  lineNumber?: number;
}