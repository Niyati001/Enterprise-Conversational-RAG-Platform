"use client";

import { motion, AnimatePresence } from "framer-motion";
import { X, FileText, ChevronDown } from "lucide-react";
import { cn } from "@/lib/utils";
import { ScrollArea } from "@/components/ui/ScrollArea";
import { Button } from "@/components/ui/Button";
import { CitationCard } from "@/components/CitationCard";
import type { Citation } from "@/lib/api";

interface EvidenceDrawerProps {
  citations: Citation[];
  activeCitationIndex: number | null;
  onCitationClick: (index: number) => void;
  onClose: () => void;
  insufficientEvidence?: boolean;
}

export function EvidenceDrawer({
  citations,
  activeCitationIndex,
  onCitationClick,
  onClose,
  insufficientEvidence,
}: EvidenceDrawerProps) {
  return (
    <AnimatePresence>
      {citations.length > 0 || insufficientEvidence ? (
        <motion.div
          initial={{ x: 360 }}
          animate={{ x: 0 }}
          exit={{ x: 360 }}
          transition={{ type: "spring", stiffness: 300, damping: 30 }}
          className="fixed inset-y-0 right-0 z-50 flex flex-col w-96 bg-zinc-950/95 backdrop-blur-sm border-l border-white/10 shadow-2xl"
        >
          <div className="flex items-center justify-between p-4 border-b border-white/10">
            <div className="flex items-center gap-2">
              <FileText className="h-5 w-5 text-indigo-400" />
              <h3 className="font-semibold text-zinc-100">Evidence & Citations</h3>
              <span className="font-mono text-xs text-zinc-500 px-2 py-0.5 bg-zinc-800 rounded">
                {citations.length}
              </span>
            </div>
            <Button variant="ghost" size="sm" onClick={onClose} aria-label="Close drawer">
              <X className="h-5 w-5" />
            </Button>
          </div>

          <div className="flex-1 overflow-hidden">
            <ScrollArea className="h-full">
              <div className="p-4 space-y-3">
                {insufficientEvidence && (
                  <motion.div
                    initial={{ opacity: 0, y: 10 }}
                    animate={{ opacity: 1, y: 0 }}
                    className="p-6 text-center"
                  >
                    <div className="mx-auto mb-4 w-12 h-12 rounded-full bg-amber-500/20 flex items-center justify-center">
                      <svg
                        className="h-6 w-6 text-amber-400"
                        fill="none"
                        stroke="currentColor"
                        viewBox="0 0 24 24"
                      >
                        <path
                          strokeLinecap="round"
                          strokeLinejoin="round"
                          strokeWidth={2}
                          d="M12 9v2m0 4h.01m-6.938 4h13.856c1.54 0 2.502-1.667 1.732-3L13.732 4c-.77-1.333-2.694-1.333-3.464 0L3.34 16c-.77 1.333.192 3 1.732 3z"
                        />
                      </svg>
                    </div>
                    <h4 className="font-medium text-zinc-100 mb-2">
                      Insufficient Evidence
                    </h4>
                    <p className="text-sm text-zinc-400">
                      No relevant documents found for this query. The system refuses
                      to hallucinate and returns this explicit refusal.
                    </p>
                  </motion.div>
                )}

                {citations.map((citation, index) => (
                  <CitationCard
                    key={citation.chunk_id}
                    citation={citation}
                    isActive={activeCitationIndex === index}
                    onClick={() => onCitationClick(index)}
                  />
                ))}
              </div>
            </ScrollArea>
          </div>

          <div className="p-4 border-t border-white/10">
            <p className="text-xs text-zinc-500 text-center">
              Click a citation to highlight it in the answer
            </p>
          </div>
        </motion.div>
      ) : null}
    </AnimatePresence>
  );
}