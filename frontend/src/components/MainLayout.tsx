"use client";

import { useState, useCallback } from "react";
import { motion } from "framer-motion";
import { TopBar } from "@/components/TopBar";
import { Sidebar } from "@/components/Sidebar";
import { ChatView } from "@/components/ChatView";
import { SearchView } from "@/components/SearchView";
import { EvidenceDrawer } from "@/components/EvidenceDrawer";
import { ImpactReviewView } from "@/components/ImpactReviewView";
import type { Citation } from "@/lib/api";
import { cn } from "@/lib/utils";

type ViewMode = "ask" | "search" | "impact-review";

export function MainLayout() {
  const [tenantId, setTenantId] = useState("11111111-1111-1111-1111-111111111111");
  const [mode, setMode] = useState<"fts" | "vector" | "hybrid">("hybrid");
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [viewMode, setViewMode] = useState<ViewMode>("impact-review");
  const [recentQueries, setRecentQueries] = useState<string[]>([]);
  const [activeCitationIndex, setActiveCitationIndex] = useState<number | null>(null);
  const [drawerCitations, setDrawerCitations] = useState<Citation[]>([]);
  const [drawerInsufficientEvidence, setDrawerInsufficientEvidence] = useState(false);

  const handlePromptClick = useCallback((prompt: string) => {
    window.dispatchEvent(new CustomEvent("regintel:prompt", { detail: prompt }));
  }, []);

  const handleRecentQueryClick = useCallback((query: string) => {
    window.dispatchEvent(new CustomEvent("regintel:prompt", { detail: query }));
  }, []);

  const handleNewInquiry = useCallback(() => {
    window.dispatchEvent(new CustomEvent("regintel:new-inquiry"));
  }, []);

  const addToHistory = useCallback((query: string) => {
    setRecentQueries((prev) => [query, ...prev.filter((q) => q !== query)].slice(0, 10));
  }, []);

  const handleCitationClick = useCallback((index: number) => {
    setActiveCitationIndex(index);
  }, []);

  const handleSetCitations = useCallback((citations: Citation[], insufficientEvidence: boolean) => {
    setDrawerCitations(citations);
    setDrawerInsufficientEvidence(insufficientEvidence);
  }, []);

  return (
    <div className="flex flex-col h-screen w-full bg-zinc-950 overflow-hidden">
      {/* Background gradient mesh */}
      <motion.div
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        className="fixed inset-0 -z-10 bg-[radial-gradient(ellipse_at_center,_var(--tw-gradient-stops))] from-indigo-500/10 via-transparent to-cyan-500/10"
        style={{
          background: `
            radial-gradient(ellipse 80% 50% at 50% -20%, rgba(99, 102, 241, 0.08), transparent),
            radial-gradient(ellipse 60% 40% at 100% 100%, rgba(34, 211, 233, 0.06), transparent),
            radial-gradient(ellipse 50% 30% at 0% 0%, rgba(99, 102, 241, 0.05), transparent)
          `
        }}
      />

      <TopBar
        tenantId={tenantId}
        onTenantChange={setTenantId}
        mode={mode}
        onModeChange={setMode}
      />

      <div className="flex flex-1 min-h-0 w-full overflow-hidden">
        <Sidebar
          isCollapsed={sidebarCollapsed}
          onToggleCollapse={() => setSidebarCollapsed(!sidebarCollapsed)}
          viewMode={viewMode}
          onViewModeChange={setViewMode}
          onNewInquiry={handleNewInquiry}
          onPromptClick={handlePromptClick}
          recentQueries={recentQueries}
          onRecentQueryClick={handleRecentQueryClick}
        />

        <div className="flex-1 flex flex-col overflow-hidden relative min-w-0">
          {viewMode === "impact-review" ? (
            <ImpactReviewView tenantId={tenantId} />
          ) : viewMode === "ask" ? (
            <ChatView
              tenantId={tenantId}
              mode={mode}
              onCitationClick={handleCitationClick}
              activeCitationIndex={activeCitationIndex}
              citations={drawerCitations}
              onNewInquiry={handleNewInquiry}
              onAddToHistory={addToHistory}
            />
          ) : (
            <SearchView
              tenantId={tenantId}
              mode={mode}
              onModeChange={setMode}
            />
          )}
        </div>

        {viewMode !== "impact-review" && (
          <EvidenceDrawer
            citations={drawerCitations}
            activeCitationIndex={activeCitationIndex}
            onCitationClick={handleCitationClick}
            onClose={() => setActiveCitationIndex(null)}
            insufficientEvidence={drawerInsufficientEvidence}
          />
        )}
      </div>
    </div>
  );
}