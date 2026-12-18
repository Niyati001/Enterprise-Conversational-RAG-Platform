"use client";

import { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import {
  Plus,
  History,
  Search,
  MessageSquare,
  ChevronLeft,
  ChevronRight,
  ExternalLink,
  GitCompare,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/Button";
import { ScrollArea } from "@/components/ui/ScrollArea";
import { Badge } from "@/components/ui/Badge";
import { useLocalStorage } from "@/hooks/useLocalStorage";

type ViewMode = "ask" | "search" | "impact-review";

const RBI_KYC_PROMPTS = [
  "What are the periodic KYC updation timelines for high-risk customers under RBI Master Direction?",
  "Explain the V-CIP technical requirements including liveness detection standards",
  "What is the beneficial ownership threshold for identifying beneficial owners?",
  "Describe CKYCR upload timelines and escalation procedures",
  "What enhanced due diligence measures apply to Politically Exposed Persons (PEPs)?",
  "Explain correspondent banking KYC requirements for respondent banks",
];

interface SidebarProps {
  isCollapsed: boolean;
  onToggleCollapse: () => void;
  viewMode: ViewMode;
  onViewModeChange: (mode: ViewMode) => void;
  onNewInquiry: () => void;
  onPromptClick: (prompt: string) => void;
  recentQueries: string[];
  onRecentQueryClick: (query: string) => void;
}

export function Sidebar({
  isCollapsed,
  onToggleCollapse,
  viewMode,
  onViewModeChange,
  onNewInquiry,
  onPromptClick,
  recentQueries,
  onRecentQueryClick,
}: SidebarProps) {
  const [hovered, setHovered] = useState(false);

  return (
    <motion.aside
      initial={false}
      animate={{ width: isCollapsed ? 64 : 280 }}
      transition={{ type: "spring", stiffness: 300, damping: 30 }}
      className={cn(
        "flex flex-col h-full bg-zinc-950/80 backdrop-blur-sm border-r border-white/10",
        "overflow-hidden relative"
      )}
    >
      <div className="flex h-14 items-center justify-between px-3 border-b border-white/10">
        {!isCollapsed && (
          <span className="font-medium text-zinc-100 truncate">Workspace</span>
        )}
        <Button
          variant="ghost"
          size="sm"
          onClick={onToggleCollapse}
          aria-label={isCollapsed ? "Expand sidebar" : "Collapse sidebar"}
          className={cn(
            "text-zinc-400 hover:text-zinc-100",
            isCollapsed && "ml-auto"
          )}
        >
          {isCollapsed ? <ChevronRight className="h-5 w-5" /> : <ChevronLeft className="h-5 w-5" />}
        </Button>
      </div>

      <div className="flex-1 overflow-hidden">
        <ScrollArea className="h-full pr-2">
          <div className="p-3 space-y-4">
            <Button
              onClick={onNewInquiry}
              variant="primary"
              className="w-full justify-start gap-2"
              disabled={isCollapsed}
            >
              <Plus className="h-4 w-4" />
              {!isCollapsed && <span>New Inquiry</span>}
            </Button>

            {!isCollapsed && (
              <>
                <div>
                  <h3 className="px-2 text-xs font-semibold text-zinc-500 uppercase tracking-wider mb-2">
                    Suggested Prompts
                  </h3>
                  <div className="space-y-1.5">
                    {RBI_KYC_PROMPTS.map((prompt, index) => (
                      <motion.button
                        key={index}
                        onClick={() => onPromptClick(prompt)}
                        initial={{ opacity: 0, x: -10 }}
                        animate={{ opacity: 1, x: 0 }}
                        transition={{ delay: index * 0.05, duration: 0.2 }}
                        className="w-full text-left px-3 py-2 text-sm text-zinc-300 hover:text-zinc-100 hover:bg-white/5 rounded-lg transition-colors"
                        style={{ whiteSpace: "normal", wordBreak: "break-word" }}
                      >
                        {prompt}
                      </motion.button>
                    ))}
                  </div>
                </div>

                {recentQueries.length > 0 && (
                  <div>
                    <h3 className="px-2 text-xs font-semibold text-zinc-500 uppercase tracking-wider mb-2">
                      Recent
                    </h3>
                    <div className="space-y-1">
                      {recentQueries.slice(0, 5).map((query, index) => (
                        <motion.button
                          key={index}
                          onClick={() => onRecentQueryClick(query)}
                          initial={{ opacity: 0, x: -10 }}
                          animate={{ opacity: 1, x: 0 }}
                          transition={{ delay: index * 0.03, duration: 0.15 }}
                          className="w-full text-left px-3 py-2 text-sm text-zinc-400 hover:text-zinc-100 hover:bg-white/5 rounded-lg transition-colors"
                          style={{ whiteSpace: "normal", wordBreak: "break-word" }}
                        >
                          {query}
                        </motion.button>
                      ))}
                    </div>
                  </div>
                )}
              </>
            )}
          </div>
        </ScrollArea>
      </div>

      <div className="border-t border-white/10 p-3">
        <div className="flex flex-col gap-2">
          <Button
            variant={viewMode === "impact-review" ? "primary" : "ghost"}
            size="sm"
            onClick={() => onViewModeChange("impact-review")}
            className={cn("flex-1", isCollapsed && "justify-center")}
            disabled={isCollapsed}
          >
            <GitCompare className="h-4 w-4" />
            {!isCollapsed && <span>Impact Review</span>}
          </Button>
          <Button
            variant={viewMode === "ask" ? "primary" : "ghost"}
            size="sm"
            onClick={() => onViewModeChange("ask")}
            className={cn("flex-1", isCollapsed && "justify-center")}
            disabled={isCollapsed}
          >
            <MessageSquare className="h-4 w-4" />
            {!isCollapsed && <span>Ask</span>}
          </Button>
          <Button
            variant={viewMode === "search" ? "primary" : "ghost"}
            size="sm"
            onClick={() => onViewModeChange("search")}
            className={cn("flex-1", isCollapsed && "justify-center")}
            disabled={isCollapsed}
          >
            <Search className="h-4 w-4" />
            {!isCollapsed && <span>Search</span>}
          </Button>
        </div>
      </div>
    </motion.aside>
  );
}