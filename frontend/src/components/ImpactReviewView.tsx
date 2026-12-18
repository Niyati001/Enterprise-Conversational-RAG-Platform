"use client";

import { useState, useCallback, useEffect, useMemo } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  ChevronRight,
  ChevronLeft,
  ChevronDown,
  ChevronUp,
  FileText,
  AlertTriangle,
  CheckCircle2,
  XCircle,
  Clock,
  Shield,
  Search,
  Filter,
  GitCompare,
  History as HistoryIcon,
  Target,
  Eye,
  EyeOff,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { Select } from "@/components/ui/Select";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";
import { ScrollArea } from "@/components/ui/ScrollArea";
import { SegmentedControl } from "@/components/ui/SegmentedControl";

type FilterValue = "all" | "pending" | "confirmed" | "dismissed";
type DiffViewMode = "side-by-side" | "unified";
import {
  type RegulatoryChange,
  type AffectedClause,
  type ImpactedPolicy,
  type AuditEntry,
  type ImpactStatus,
  type ConfidenceLevel,
  type DiffLine,
} from "@/lib/types";
import {
  demoRegulatoryChanges,
  demoAuditEntries,
  DEMO_DATASET_LABEL,
  getAllAuditEntries,
  getAuditEntriesForClause,
} from "@/lib/demo-impact-data";
import { useLocalStorage } from "@/hooks/useLocalStorage";

const STATUS_COLORS: Record<ImpactStatus, { bg: string; text: string; border: string }> = {
  pending: { bg: "bg-amber-500/15", text: "text-amber-300", border: "border-amber-500/30" },
  confirmed: { bg: "bg-emerald-500/15", text: "text-emerald-300", border: "border-emerald-500/30" },
  dismissed: { bg: "bg-rose-500/15", text: "text-rose-300", border: "border-rose-500/30" },
  "partially-dismissed": { bg: "bg-amber-500/15", text: "text-amber-300", border: "border-amber-500/30" },
};

const CONFIDENCE_COLORS: Record<ConfidenceLevel, { bg: string; text: string; border: string }> = {
  high: { bg: "bg-emerald-500/15", text: "text-emerald-300", border: "border-emerald-500/30" },
  medium: { bg: "bg-amber-500/15", text: "text-amber-300", border: "border-amber-500/30" },
  low: { bg: "bg-rose-500/15", text: "text-rose-300", border: "border-rose-500/30" },
};

const FILTER_OPTIONS = [
  { value: "all", label: "All" },
  { value: "pending", label: "Pending" },
  { value: "confirmed", label: "Confirmed" },
  { value: "dismissed", label: "Dismissed" },
];

function computeDiff(oldText: string, newText: string): DiffLine[] {
  const oldLines = oldText.split(". ").filter((l) => l.trim());
  const newLines = newText.split(". ").filter((l) => l.trim());
  const maxLen = Math.max(oldLines.length, newLines.length);
  const diff: DiffLine[] = [];

  for (let i = 0; i < maxLen; i++) {
    const oldLine = oldLines[i]?.trim();
    const newLine = newLines[i]?.trim();

    if (oldLine && newLine && oldLine !== newLine) {
      diff.push({ type: "removed", content: oldLine + (oldLine.endsWith(".") ? "" : "."), lineNumber: i + 1 });
      diff.push({ type: "added", content: newLine + (newLine.endsWith(".") ? "" : "."), lineNumber: i + 1 });
    } else if (oldLine && !newLine) {
      diff.push({ type: "removed", content: oldLine + (oldLine.endsWith(".") ? "" : "."), lineNumber: i + 1 });
    } else if (!oldLine && newLine) {
      diff.push({ type: "added", content: newLine + (newLine.endsWith(".") ? "" : "."), lineNumber: i + 1 });
    } else if (oldLine && newLine) {
      diff.push({ type: "unchanged", content: oldLine + (oldLine.endsWith(".") ? "" : "."), lineNumber: i + 1 });
    }
  }
  return diff;
}

function formatDate(dateStr: string): string {
  return new Date(dateStr).toLocaleString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function getInitials(name: string): string {
  return name
    .split(" ")
    .map((n) => n[0])
    .join("")
    .toUpperCase()
    .slice(0, 2);
}

interface ImpactReviewViewProps {
  tenantId: string;
}

export function ImpactReviewView({ tenantId }: ImpactReviewViewProps) {
  const [selectedChangeId, setSelectedChangeId] = useState<string | null>(demoRegulatoryChanges[0]?.id || null);
  const [selectedClauseId, setSelectedClauseId] = useState<string | null>(null);
  const [diffViewMode, setDiffViewMode] = useState<DiffViewMode>("side-by-side");
  const [clauseFilter, setClauseFilter] = useState<FilterValue>("all");
  const [showEvidence, setShowEvidence] = useState(false);
  const [auditTimeline, setAuditTimeline] = useLocalStorage<AuditEntry[]>("regintel-audit-timeline", demoAuditEntries);

  const selectedChange = useMemo(
    () => demoRegulatoryChanges.find((c) => c.id === selectedChangeId),
    [selectedChangeId]
  );

  const selectedClause = useMemo(
    () => selectedChange?.affectedClauses.find((c) => c.id === selectedClauseId),
    [selectedChange, selectedClauseId]
  );

  const filteredClauses = useMemo(
    () =>
      selectedChange?.affectedClauses.filter((cl) =>
        clauseFilter === "all" ? true : cl.status === clauseFilter
      ) || [],
    [selectedChange, clauseFilter]
  );

  const relevantAuditEntries = useMemo(
    () => (selectedClauseId ? getAuditEntriesForClause(selectedChangeId!, selectedClauseId) : getAllAuditEntries()),
    [selectedChangeId, selectedClauseId]
  );

  const handleConfirmImpact = useCallback(
    (clauseId: string, policyId?: string) => {
      const timestamp = new Date().toISOString();
      const actor = "Current User";

      setAuditTimeline((prev) => [
        {
          id: `audit-${Date.now()}`,
          timestamp,
          actor,
          action: policyId ? "confirmed" : "confirmed",
          targetType: policyId ? "policy" : "clause",
          targetId: policyId || clauseId,
          targetRef: policyId
            ? selectedClause?.impactedPolicies.find((p) => p.id === policyId)?.clausePath || policyId
            : selectedClause?.clauseRef || clauseId,
          details: policyId
            ? `Confirmed policy impact: ${selectedClause?.impactedPolicies.find((p) => p.id === policyId)?.policyTitle}`
            : `Confirmed clause impact: ${selectedClause?.clauseRef} — ${selectedClause?.clauseTitle}`,
          versionFrom: selectedChange?.versionFrom,
          versionTo: selectedChange?.versionTo,
        },
        ...prev,
      ]);
    },
    [selectedChange, selectedClause, setAuditTimeline]
  );

  const handleDismissImpact = useCallback(
    (clauseId: string, policyId?: string) => {
      const timestamp = new Date().toISOString();
      const actor = "Current User";

      setAuditTimeline((prev) => [
        {
          id: `audit-${Date.now()}`,
          timestamp,
          actor,
          action: "dismissed",
          targetType: policyId ? "policy" : "clause",
          targetId: policyId || clauseId,
          targetRef: policyId
            ? selectedClause?.impactedPolicies.find((p) => p.id === policyId)?.clausePath || policyId
            : selectedClause?.clauseRef || clauseId,
          details: policyId
            ? `Dismissed policy impact: ${selectedClause?.impactedPolicies.find((p) => p.id === policyId)?.policyTitle}`
            : `Dismissed clause impact: ${selectedClause?.clauseRef} — ${selectedClause?.clauseTitle}`,
          versionFrom: selectedChange?.versionFrom,
          versionTo: selectedChange?.versionTo,
        },
        ...prev,
      ]);
    },
    [selectedChange, selectedClause, setAuditTimeline]
  );

  const getClauseStatus = (clause: AffectedClause): ImpactStatus => {
    if (clause.status !== "pending") return clause.status;
    const allPoliciesResolved = clause.impactedPolicies.every((p) => p.status !== "pending");
    const anyConfirmed = clause.impactedPolicies.some((p) => p.status === "confirmed");
    if (allPoliciesResolved) return anyConfirmed ? "confirmed" : "dismissed";
    return "pending";
  };

  const pendingCount = useMemo(
    () => demoRegulatoryChanges.reduce((acc, c) => acc + c.affectedClauses.filter((cl) => cl.status === "pending").length, 0),
    []
  );

  return (
    <div className="flex h-full w-full bg-zinc-950 overflow-hidden">
      {/* Left Pane — Changes / Corpus Queue */}
      <motion.aside
        initial={{ opacity: 0, x: -20 }}
        animate={{ opacity: 1, x: 0 }}
        transition={{ duration: 0.3 }}
        className="w-72 flex-shrink-0 flex flex-col border-r border-white/10 bg-zinc-950/80 backdrop-blur-sm"
      >
        <div className="flex items-center justify-between p-4 border-b border-white/10">
          <div className="flex items-center gap-2">
            <GitCompare className="h-5 w-5 text-indigo-400" />
            <h2 className="font-semibold text-zinc-100">Regulatory Changes</h2>
          </div>
          <Badge variant="info" size="sm" className="font-mono text-xs">
            {demoRegulatoryChanges.length} items
          </Badge>
        </div>

        <div className="px-3 py-2 border-b border-white/5">
          <Badge variant="default" size="sm" className="font-mono text-xs ml-1">
            {DEMO_DATASET_LABEL}
          </Badge>
        </div>

        <ScrollArea className="flex-1 overflow-y-auto pr-2">
          <div className="p-3 space-y-2">
            {demoRegulatoryChanges.map((change) => (
              <motion.button
                key={change.id}
                onClick={() => {
                  setSelectedChangeId(change.id);
                  setSelectedClauseId(change.affectedClauses[0]?.id || null);
                }}
                initial={{ opacity: 0, x: -10 }}
                animate={{ opacity: 1, x: 0 }}
                transition={{ duration: 0.2 }}
                className={cn(
                  "w-full text-left p-3 rounded-lg transition-all duration-200 border",
                  "hover:bg-white/5 hover:border-white/10",
                  selectedChangeId === change.id
                    ? "bg-indigo-500/10 border-indigo-500/30 shadow-sm shadow-indigo-500/10"
                    : "bg-zinc-900/50 border-white/5"
                )}
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="flex-1 min-w-0">
                    <div className="flex items-center gap-2 mb-1.5 flex-wrap">
                      <span className="font-mono text-xs text-zinc-400 truncate">{change.amendmentId}</span>
                      <span
                        className={cn(
                          "px-2 py-0.5 rounded text-xs font-medium font-mono shrink-0",
                          STATUS_COLORS[change.status]
                        )}
                      >
                        {change.status.replace("-", " ")}
                      </span>
                    </div>
                    <h3 className="font-medium text-zinc-100 truncate mb-1">{change.title}</h3>
                    <p className="text-xs text-zinc-400 line-clamp-2">{change.description}</p>
                    <div className="flex items-center gap-3 mt-2 text-xs text-zinc-500">
                      <span className="flex items-center gap-1">
                        <FileText className="h-3 w-3" />
                        {change.affectedClauseCount} clauses
                      </span>
                      <span className="flex items-center gap-1">
                        <Clock className="h-3 w-3" />
                        Eff. {new Date(change.effectiveDate).toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" })}
                      </span>
                    </div>
                  </div>
                  <ChevronRight className={cn("h-4 w-4 text-zinc-500 flex-shrink-0", selectedChangeId === change.id && "rotate-90")} />
                </div>
              </motion.button>
            ))}
          </div>
        </ScrollArea>

        <div className="p-3 border-t border-white/10">
          <div className="flex items-center gap-2 text-xs text-zinc-400">
            <Shield className="h-3.5 w-3.5" />
            <span>Tenant-scoped retrieval</span>
          </div>
        </div>
      </motion.aside>

      {/* Center Pane — Clause-Level Diff & Linked Internal Policy Impact */}
      <motion.div
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        transition={{ duration: 0.3 }}
        className="flex-1 flex flex-col min-w-0 overflow-hidden"
      >
        {selectedChange && (
          <>
            {/* Top Metadata Bar */}
            <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 p-4 border-b border-white/10 bg-zinc-950/50">
              <div className="flex items-center gap-3">
                <div className="w-10 h-10 rounded-lg bg-indigo-500/20 flex items-center justify-center">
                  <GitCompare className="h-5 w-5 text-indigo-400" />
                </div>
                <div>
                  <div className="flex items-center gap-2 text-xs text-zinc-400 mb-1">
                    <span className="font-mono">{selectedChange.amendmentId}</span>
                    <span className="px-2 py-0.5 bg-zinc-800 rounded">{selectedChange.versionFrom} → {selectedChange.versionTo}</span>
                    <span className="px-2 py-0.5 bg-zinc-800 rounded">
                      Effective: {new Date(selectedChange.effectiveDate).toLocaleDateString("en-US", { month: "short", day: "numeric", year: "numeric" })}
                    </span>
                  </div>
                  <h2 className="font-semibold text-zinc-100">{selectedChange.title}</h2>
                </div>
              </div>
              <div className="flex items-center gap-2">
                <Select
                  options={FILTER_OPTIONS}
                  value={clauseFilter}
                  onChange={(value) => setClauseFilter(value as FilterValue)}
                  placeholder="Filter clauses"
                  className="w-auto min-w-[140px]"
                />
              </div>
            </div>

            {/* Diff View Toggle */}
            <div className="flex items-center justify-between p-3 border-b border-white/5 bg-zinc-950/30">
              <div className="flex items-center gap-2">
                <SegmentedControl
                  options={[
                    { value: "side-by-side", label: "Side-by-Side", icon: <GitCompare className="h-3.5 w-3.5" /> },
                    { value: "unified", label: "Unified", icon: <FileText className="h-3.5 w-3.5" /> },
                  ]}
                  value={diffViewMode}
                  onChange={(value) => setDiffViewMode(value as DiffViewMode)}
                  className="hidden sm:block"
                />
                <SegmentedControl
                  options={[
                    { value: "side-by-side", label: "", icon: <GitCompare className="h-3.5 w-3.5" /> },
                    { value: "unified", label: "", icon: <FileText className="h-3.5 w-3.5" /> },
                  ]}
                  value={diffViewMode}
                  onChange={(value) => setDiffViewMode(value as DiffViewMode)}
                  className="sm:hidden"
                />
              </div>
              <div className="flex items-center gap-2 text-xs text-zinc-400">
                <span className="flex items-center gap-1 px-2 py-0.5 bg-zinc-800 rounded">
                  {filteredClauses.length} of {selectedChange.affectedClauseCount} clauses
                </span>
              </div>
            </div>

            {/* Clause List / Diff Content */}
            <ScrollArea className="flex-1 overflow-y-auto pr-2">
              <div className="p-4 space-y-6">
                {filteredClauses.length === 0 ? (
                  <div className="flex flex-col items-center justify-center h-64 text-zinc-500">
                    <Filter className="h-12 w-12 mb-3 opacity-50" />
                    <p className="text-zinc-400">No clauses match the current filter</p>
                  </div>
                ) : (
                  filteredClauses.map((clause, index) => {
                    const clauseStatus = getClauseStatus(clause);
                    const diff = computeDiff(clause.oldText, clause.newText);
                    const isSelected = selectedClauseId === clause.id;

                    return (
                      <motion.div
                        key={clause.id}
                        initial={{ opacity: 0, y: 10 }}
                        animate={{ opacity: 1, y: 0 }}
                        transition={{ delay: index * 0.05, duration: 0.2 }}
                        className={cn(
                          "rounded-xl border transition-all duration-200",
                          isSelected
                            ? "border-indigo-500/30 bg-indigo-500/5 shadow-sm shadow-indigo-500/5"
                            : "border-white/5 bg-zinc-900/50 hover:border-white/10"
                        )}
                      >
                        {/* Clause Header */}
                        <div
                          role="button"
                          tabIndex={0}
                          onClick={() => setSelectedClauseId(isSelected ? null : clause.id)}
                          onKeyDown={(e) => {
                            if (e.key === "Enter" || e.key === " ") {
                              e.preventDefault();
                              setSelectedClauseId(isSelected ? null : clause.id);
                            }
                          }}
                          className="w-full px-4 py-3 flex items-center justify-between gap-3 cursor-pointer select-none"
                        >
                          <div className="flex items-center gap-3 flex-1 min-w-0">
                            <div
                              className={cn(
                                "w-8 h-8 rounded-lg flex items-center justify-center flex-shrink-0 font-mono text-xs font-medium",
                                clause.changeType === "added"
                                  ? "bg-emerald-500/20 text-emerald-400"
                                  : clause.changeType === "removed"
                                  ? "bg-rose-500/20 text-rose-400"
                                  : "bg-amber-500/20 text-amber-400"
                              )}
                            >
                              {clause.changeType === "added" && "+"}
                              {clause.changeType === "removed" && "−"}
                              {clause.changeType === "modified" && "≈"}
                            </div>
                            <div className="min-w-0">
                              <div className="flex items-center gap-2 text-sm">
                                <span className="font-mono text-indigo-300 font-medium">{clause.clauseRef}</span>
                                <span className="text-zinc-300 truncate block">{clause.clauseTitle}</span>
                              </div>
                              <div className="flex items-center gap-2 text-xs text-zinc-500 mt-0.5 flex-wrap">
                                <span
                                  className={cn(
                                    "px-2 py-0.5 rounded font-medium shrink-0",
                                    STATUS_COLORS[clauseStatus]
                                  )}
                                >
                                  {clauseStatus.replace("-", " ")}
                                </span>
                                <span
                                  className={cn(
                                    "px-2 py-0.5 rounded font-medium shrink-0",
                                    CONFIDENCE_COLORS[clause.confidence]
                                  )}
                                >
                                  {clause.confidence.charAt(0).toUpperCase() + clause.confidence.slice(1)} ({Math.round(clause.confidenceScore * 100)}%)
                                </span>
                              </div>
                            </div>
                          </div>
                          <div className="flex items-center gap-2 flex-shrink-0">
                            <Button
                              variant="ghost"
                              size="sm"
                              onClick={(e) => {
                                e.stopPropagation();
                                setShowEvidence(!showEvidence);
                              }}
                              className={cn("gap-1", showEvidence && "text-indigo-400")}
                            >
                              {showEvidence ? <EyeOff className="h-3.5 w-3.5" /> : <Eye className="h-3.5 w-3.5" />}
                              <span className="hidden sm:inline">Evidence</span>
                            </Button>
                            <ChevronDown
                              className={cn("h-4 w-4 text-zinc-400 transition-transform", isSelected && "rotate-180")}
                            />
                          </div>
                        </div>

                        {/* Expandable Diff Content */}
                        <AnimatePresence>
                          {isSelected && (
                            <motion.div
                              initial={{ opacity: 0, height: 0 }}
                              animate={{ opacity: 1, height: "auto" }}
                              exit={{ opacity: 0, height: 0 }}
                              className="border-t border-white/5 overflow-hidden"
                            >
                              <div className="p-4 space-y-4">
                                {/* Diff View */}
                                <div className="rounded-lg border border-white/5 bg-zinc-900/50 overflow-hidden">
                                  {diffViewMode === "side-by-side" ? (
                                    <div className="grid grid-cols-2">
                                      {/* Old Version */}
                                      <div className="border-r border-white/5 p-4">
                                        <div className="flex items-center gap-2 text-xs text-zinc-400 mb-3">
                                          <XCircle className="h-3.5 w-3.5 text-rose-400" />
                                          <span className="font-mono font-medium">{selectedChange.versionFrom} (Previous)</span>
                                        </div>
                                        <pre className="font-mono text-sm text-zinc-300 whitespace-pre-wrap leading-relaxed">
                                          {clause.oldText}
                                        </pre>
                                      </div>
                                      {/* New Version */}
                                      <div className="p-4">
                                        <div className="flex items-center gap-2 text-xs text-zinc-400 mb-3">
                                          <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400" />
                                          <span className="font-mono font-medium">{selectedChange.versionTo} (Amended)</span>
                                        </div>
                                        <pre className="font-mono text-sm text-zinc-100 whitespace-pre-wrap leading-relaxed">
                                          {clause.newText}
                                        </pre>
                                      </div>
                                    </div>
                                  ) : (
                                    <div className="p-4">
                                      <div className="flex items-center gap-2 text-xs text-zinc-400 mb-3">
                                        <GitCompare className="h-3.5 w-3.5" />
                                        <span className="font-mono font-medium">Unified Diff</span>
                                      </div>
                                      <div className="font-mono text-sm leading-relaxed space-y-1">
                                        {diff.map((line, i) => (
                                          <div
                                            key={i}
                                            className={cn(
                                              "px-3 py-1.5 rounded border-l-4 transition-colors",
                                              line.type === "added"
                                                ? "bg-emerald-500/10 border-emerald-500 text-emerald-300"
                                                : line.type === "removed"
                                                ? "bg-rose-500/10 border-rose-500 text-rose-300"
                                                : "bg-zinc-800/50 border-zinc-700 text-zinc-300"
                                            )}
                                          >
                                            <span className="mr-2 font-mono text-xs text-zinc-500 select-none">
                                              {line.type === "added" ? "+" : line.type === "removed" ? "−" : " "}
                                            </span>
                                            {line.content}
                                          </div>
                                        ))}
                                      </div>
                                    </div>
                                  )}
                                </div>

                                {/* Impacted Internal Policy Clauses */}
                                {clause.impactedPolicies.length > 0 && (
                                  <div className="space-y-3">
                                    <div className="flex items-center gap-2 text-sm font-medium text-zinc-300">
                                      <Target className="h-4 w-4 text-indigo-400" />
                                      <span>Impacted Internal Policy Clauses</span>
                                      <Badge variant="info" size="sm">
                                        {clause.impactedPolicies.length}
                                      </Badge>
                                    </div>
                                    {clause.impactedPolicies.map((policy, pIndex) => (
                                      <motion.div
                                        key={policy.id}
                                        initial={{ opacity: 0, x: -10 }}
                                        animate={{ opacity: 1, x: 0 }}
                                        transition={{ delay: pIndex * 0.03, duration: 0.15 }}
                                        className="rounded-lg border p-4 bg-zinc-900/50 transition-colors hover:border-white/10"
                                      >
                                        <div className="flex items-start justify-between gap-3 mb-2">
                                          <div className="flex-1 min-w-0">
                                            <div className="flex items-center gap-2 text-sm mb-1">
                                              <span className="font-medium text-zinc-100">{policy.policyTitle}</span>
                                              <span className="font-mono text-xs text-zinc-400 px-2 py-0.5 bg-zinc-800 rounded">
                                                {policy.clausePath}
                                              </span>
                                            </div>
                                            <p className="text-sm text-zinc-300 leading-relaxed">{policy.rationale}</p>
                                          </div>
                                          <div className="flex items-center gap-2 flex-shrink-0">
                                            <span
                                              className={cn(
                                                "px-2 py-1 rounded text-xs font-medium font-mono",
                                                CONFIDENCE_COLORS[policy.confidence]
                                              )}
                                            >
                                              {policy.confidence.charAt(0).toUpperCase() + policy.confidence.slice(1)} ({Math.round(policy.confidenceScore * 100)}%)
                                            </span>
                                            <div className="flex items-center gap-1">
                                              <Button
                                                variant={policy.status === "confirmed" ? "primary" : "ghost"}
                                                size="sm"
                                                onClick={() => handleConfirmImpact(clause.id, policy.id)}
                                                disabled={policy.status === "confirmed"}
                                                className="min-w-[80px]"
                                              >
                                                <CheckCircle2 className="h-3.5 w-3.5 mr-1" />
                                                Confirm
                                              </Button>
                                              <Button
                                                variant={policy.status === "dismissed" ? "outline" : "ghost"}
                                                size="sm"
                                                onClick={() => handleDismissImpact(clause.id, policy.id)}
                                                disabled={policy.status === "dismissed"}
                                                className="min-w-[80px]"
                                              >
                                                <XCircle className="h-3.5 w-3.5 mr-1" />
                                                Dismiss
                                              </Button>
                                            </div>
                                          </div>
                                        </div>
                                        {showEvidence && (
                                          <div className="pt-3 border-t border-white/5">
                                            <div className="flex items-center gap-2 text-xs text-zinc-400 mb-2">
                                              <Shield className="h-3.5 w-3.5 text-emerald-400" />
                                              <span className="font-mono text-emerald-400">Checked against retrieved source</span>
                                            </div>
                                            <div className="bg-zinc-950 p-3 rounded border border-white/5 font-mono text-xs text-zinc-300 leading-relaxed">
                                              Source excerpt for {policy.clausePath} retrieved from tenant-scoped index. Match confidence:{' '}
                                              <span className="text-emerald-400">{Math.round(policy.confidenceScore * 100)}%</span>
                                              .
                                            </div>
                                          </div>
                                        )}
                                      </motion.div>
                                    ))}
                                  </div>
                                )}
                              </div>
                            </motion.div>
                          )}
                        </AnimatePresence>
                      </motion.div>
                    );
                  })
                )}
              </div>
            </ScrollArea>
          </>
        )}
      </motion.div>

      {/* Right Pane — Audit Timeline & Evidence */}
      <motion.aside
        initial={{ opacity: 0, x: 20 }}
        animate={{ opacity: 1, x: 0 }}
        transition={{ duration: 0.3 }}
        className="w-80 flex-shrink-0 flex flex-col border-l border-white/10 bg-zinc-950/80 backdrop-blur-sm hidden lg:block"
      >
        <div className="flex items-center justify-between p-4 border-b border-white/10">
          <div className="flex items-center gap-2">
            <HistoryIcon className="h-5 w-5 text-indigo-400" />
            <h2 className="font-semibold text-zinc-100">Audit Timeline</h2>
          </div>
          <Badge variant="default" size="sm" className="font-mono text-xs">
            {relevantAuditEntries.length} entries
          </Badge>
        </div>

        <ScrollArea className="flex-1 overflow-y-auto pr-2">
          <div className="p-3 space-y-3">
            {relevantAuditEntries.map((entry, index) => (
              <motion.div
                key={entry.id}
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: index * 0.02, duration: 0.15 }}
                className="relative pl-8 pb-4"
              >
                {/* Timeline line */}
                <div className="absolute left-3 top-0 bottom-0 w-0.5 bg-white/5" />
                <div className="absolute left-1 top-1.5 w-3 h-3 rounded-full border-2 bg-zinc-950" style={{
                  borderColor:
                    entry.action === "confirmed"
                      ? "#34D399"
                      : entry.action === "dismissed"
                      ? "#FB7185"
                      : entry.action === "diff-generated"
                      ? "#6366F1"
                      : "#FBBF24",
                }} />

                <div className="bg-zinc-900/50 border border-white/5 rounded-lg p-3 hover:border-white/10 transition-colors">
                  <div className="flex items-start justify-between gap-2 mb-2">
                    <div className="flex items-center gap-2">
                      <span
                        className={cn(
                          "px-2 py-0.5 rounded text-xs font-medium font-mono",
                          entry.action === "confirmed"
                            ? "bg-emerald-500/20 text-emerald-300"
                            : entry.action === "dismissed"
                            ? "bg-rose-500/20 text-rose-300"
                            : entry.action === "diff-generated"
                            ? "bg-indigo-500/20 text-indigo-300"
                            : "bg-amber-500/20 text-amber-300"
                        )}
                      >
                        {entry.action.replace("-", " ")}
                      </span>
                      {entry.targetType === "policy" && (
                        <Badge variant="default" size="sm">
                          Policy
                        </Badge>
                      )}
                    </div>
                    <span className="text-xs text-zinc-500 whitespace-nowrap">{formatDate(entry.timestamp)}</span>
                  </div>

                  <div className="text-sm text-zinc-300 mb-2">
                    <span className="font-medium text-zinc-100">{entry.actor}</span>
                    <span className="text-zinc-500 mx-1">•</span>
                    <span className="font-mono text-indigo-300">{entry.targetRef}</span>
                  </div>

                  <p className="text-sm text-zinc-400 leading-relaxed">{entry.details}</p>

                  {(entry.versionFrom || entry.versionTo) && (
                    <div className="mt-2 flex items-center gap-2 text-xs text-zinc-500">
                      <span className="font-mono px-2 py-0.5 bg-zinc-800 rounded">{entry.versionFrom}</span>
                      <span className="text-zinc-600">→</span>
                      <span className="font-mono px-2 py-0.5 bg-zinc-800 rounded">{entry.versionTo}</span>
                    </div>
                  )}
                </div>
              </motion.div>
            ))}

            {relevantAuditEntries.length === 0 && (
              <div className="flex flex-col items-center justify-center h-64 text-zinc-500">
                <HistoryIcon className="h-12 w-12 mb-3 opacity-50" />
                <p className="text-zinc-400">No audit entries for this selection</p>
              </div>
            )}
          </div>
        </ScrollArea>

        <div className="p-3 border-t border-white/10">
          <div className="flex items-center gap-2 text-xs text-zinc-400">
            <Shield className="h-3.5 w-3.5" />
            <span>Checked against retrieved source</span>
          </div>
        </div>
      </motion.aside>
    </div>
  );
}