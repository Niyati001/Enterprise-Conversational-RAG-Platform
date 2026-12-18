"use client";

import { motion } from "framer-motion";
import { cn } from "@/lib/utils";
import { Badge } from "@/components/ui/Badge";
import { parseMarkdownHighlights } from "@/lib/utils";
import type { Citation } from "@/lib/api";

interface CitationCardProps {
  citation: Citation;
  isActive: boolean;
  onClick: () => void;
  onPulse?: () => void;
}

export function CitationCard({ citation, isActive, onClick, onPulse }: CitationCardProps) {
  return (
    <motion.div
      layout
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.2 }}
      whileHover={{ y: -2 }}
      whileTap={{ scale: 0.98 }}
      onClick={onClick}
      className={cn(
        "group relative p-4 bg-zinc-950/50 border rounded-xl cursor-pointer transition-all duration-200",
        "hover:border-indigo-500/30 hover:bg-zinc-950/80",
        isActive
          ? "border-indigo-500/50 bg-indigo-500/10 ring-1 ring-indigo-500/20"
          : "border-white/10"
      )}
    >
      <div className="flex items-start gap-3">
        <motion.span
          key={citation.index}
          initial={{ scale: 0 }}
          animate={{ scale: 1 }}
          transition={{ type: "spring", stiffness: 300, damping: 20 }}
          className="flex-shrink-0 flex items-center justify-center w-7 h-7 rounded bg-indigo-500/20 text-indigo-300 font-mono font-bold text-sm border border-indigo-500/30"
        >
          {citation.index}
        </motion.span>

        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 mb-2">
            <h4 className="font-medium text-zinc-100 truncate pr-2">{citation.title}</h4>
            <Badge variant="default" size="sm" className="font-mono">
              § {citation.clause_path}
            </Badge>
          </div>

          <div className="flex items-center gap-3 mb-2">
            <div className="flex-1 h-1.5 bg-zinc-800 rounded-full overflow-hidden">
              <motion.div
                initial={{ width: 0 }}
                animate={{ width: `${Math.round(citation.score * 100)}%` }}
                transition={{ type: "spring", stiffness: 200, damping: 20, delay: 0.1 }}
                className="h-full bg-gradient-to-r from-indigo-500 to-cyan-500 rounded-full"
              />
            </div>
            <span className="font-mono text-xs text-zinc-400 w-12 text-right">
              {citation.score.toFixed(3)}
            </span>
          </div>

          <div className="text-sm text-zinc-300 line-clamp-3">
            {parseMarkdownHighlights(citation.snippet)}
          </div>

          <div className="mt-3 flex items-center gap-2 text-xs text-zinc-500 font-mono">
            <span className="truncate">
              Chunk: {citation.chunk_id.slice(0, 8)}…
            </span>
            <span className="text-white/30">|</span>
            <span className="truncate">
              Doc: {citation.document_id.slice(0, 8)}…
            </span>
          </div>
        </div>
      </div>

      {isActive && (
        <motion.div
          initial={{ opacity: 0, scaleX: 0 }}
          animate={{ opacity: 1, scaleX: 1 }}
          exit={{ opacity: 0, scaleX: 0 }}
          className="absolute left-0 top-0 bottom-0 w-1 bg-gradient-to-b from-indigo-500 to-cyan-500 rounded-l-xl"
        />
      )}
    </motion.div>
  );
}