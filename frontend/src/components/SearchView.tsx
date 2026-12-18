"use client";

import { useState, useCallback } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { Search, Filter, ChevronDown, ChevronUp, FileText } from "lucide-react";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { Select } from "@/components/ui/Select";
import { ScrollArea } from "@/components/ui/ScrollArea";
import { Badge } from "@/components/ui/Badge";
import { parseMarkdownHighlights } from "@/lib/utils";
import { searchChunks, type SearchMode, type SearchResult, type SearchResponse } from "@/lib/api";

interface SearchViewProps {
  tenantId: string;
  mode: SearchMode;
  onModeChange: (mode: SearchMode) => void;
}

const DOC_TYPE_OPTIONS = [
  { value: "", label: "All Types" },
  { value: "regulation", label: "Regulation" },
  { value: "guidance", label: "Guidance" },
  { value: "standard", label: "Standard" },
];

export function SearchView({ tenantId, mode, onModeChange }: SearchViewProps) {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<SearchResult[]>([]);
  const [total, setTotal] = useState(0);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [limit, setLimit] = useState(10);
  const [docType, setDocType] = useState("");
  const [showFilters, setShowFilters] = useState(false);

  const handleSearch = useCallback(async () => {
    if (!query.trim()) return;
    setIsLoading(true);
    setError(null);
    try {
      const response: SearchResponse = await searchChunks({
        tenant_id: tenantId,
        q: query,
        limit,
        mode,
        doc_type: docType || null,
      });
      setResults(response.results);
      setTotal(response.total);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Search failed");
      setResults([]);
      setTotal(0);
    } finally {
      setIsLoading(false);
    }
  }, [tenantId, query, limit, mode, docType]);

  const handleKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === "Enter") {
      handleSearch();
    }
  };

  return (
    <div className="flex flex-col h-full bg-zinc-950/50">
      <div className="p-4 border-b border-white/10">
        <div className="max-w-4xl mx-auto space-y-4">
          <div className="flex items-center gap-2">
            <h2 className="text-xl font-semibold text-zinc-100">Chunk Inspector</h2>
            <Badge variant="info" size="sm">
              Raw Search Results
            </Badge>
          </div>

          <div className="relative">
            <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-5 w-5 text-zinc-500" />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              onKeyDown={handleKeyDown}
              placeholder="Search chunks… (Enter to search)"
              className={cn(
                "w-full bg-zinc-900/50 border border-white/10 rounded-xl px-10 py-3 text-zinc-100 placeholder:text-zinc-500",
                "focus:outline-none focus:ring-2 focus:ring-indigo-500/50 focus:border-transparent",
                "transition-colors"
              )}
            />
            <Button
              onClick={handleSearch}
              disabled={isLoading || !query.trim()}
              className="absolute right-2 top-1/2 -translate-y-1/2"
              size="sm"
            >
              {isLoading ? (
                <svg className="animate-spin h-4 w-4" viewBox="0 0 24 24">
                  <circle
                    className="opacity-25"
                    cx="12"
                    cy="12"
                    r="10"
                    stroke="currentColor"
                    strokeWidth="4"
                    fill="none"
                  />
                  <path
                    className="opacity-75"
                    fill="currentColor"
                    d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"
                  />
                </svg>
              ) : (
                <span>Search</span>
              )}
            </Button>
          </div>

          <div className="flex items-center gap-3 flex-wrap">
            <Select
              options={[
                { value: "hybrid", label: "Hybrid" },
                { value: "fts", label: "FTS" },
                { value: "vector", label: "Vector" },
              ]}
              value={mode}
              onChange={(value) => onModeChange(value as SearchMode)}
              className="w-auto min-w-[120px]"
            />
            <Select
              options={DOC_TYPE_OPTIONS}
              value={docType}
              onChange={setDocType}
              className="w-auto min-w-[140px]"
            />
            <Input
              type="number"
              value={limit}
              onChange={(e) => setLimit(parseInt(e.target.value) || 10)}
              min={1}
              max={50}
              className="w-auto min-w-[80px]"
              placeholder="Limit"
            />
            <Button
              variant="ghost"
              size="sm"
              onClick={() => setShowFilters(!showFilters)}
              className="ml-auto"
            >
              {showFilters ? (
                <>
                  <ChevronUp className="h-4 w-4 mr-1" />
                  Hide Filters
                </>
              ) : (
                <>
                  <Filter className="h-4 w-4 mr-1" />
                  Filters
                </>
              )}
            </Button>
          </div>

          {showFilters && (
            <motion.div
              initial={{ opacity: 0, height: 0 }}
              animate={{ opacity: 1, height: "auto" }}
              exit={{ opacity: 0, height: 0 }}
              className="pt-2 border-t border-white/10"
            >
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                <div>
                  <label className="block text-xs text-zinc-400 mb-1">Offset</label>
                  <Input
                    type="number"
                    min={0}
                    placeholder="0"
                    className="text-sm"
                  />
                </div>
              </div>
            </motion.div>
          )}
        </div>
      </div>

      {error && (
        <motion.div
          initial={{ opacity: 0, y: -10 }}
          animate={{ opacity: 1, y: 0 }}
          className="mx-4 mb-4 p-4 bg-red-500/10 border border-red-500/30 rounded-xl text-red-400 text-sm"
        >
          Error: {error}
        </motion.div>
      )}

      <div className="flex-1 overflow-hidden">
        {results.length === 0 && !isLoading && query ? (
          <div className="flex-1 flex flex-col items-center justify-center p-8 text-center">
            <FileText className="h-12 w-12 text-zinc-600 mb-4" />
            <h3 className="text-zinc-400">No results found</h3>
            <p className="text-zinc-500 text-sm mt-1">Try adjusting your query or filters</p>
          </div>
        ) : (
          <ScrollArea className="h-full">
            <div className="p-4 space-y-3 max-w-4xl mx-auto">
              {results.length > 0 && (
                <div className="mb-4 flex items-center justify-between text-sm text-zinc-400">
                  <span>{total} result{total !== 1 ? "s" : ""} found</span>
                  <span className="font-mono">
                    Mode: <span className="text-indigo-400 capitalize">{mode}</span>
                  </span>
                </div>
              )}
              <AnimatePresence mode="popLayout">
                {results.map((result, index) => (
                  <motion.div
                    key={result.chunk_id}
                    initial={{ opacity: 0, y: 20 }}
                    animate={{ opacity: 1, y: 0 }}
                    exit={{ opacity: 0, y: -20 }}
                    transition={{ delay: index * 0.03, duration: 0.2 }}
                    className="group p-4 bg-zinc-900/50 border border-white/10 rounded-xl hover:border-indigo-500/30 hover:bg-zinc-900/80 transition-all"
                  >
                    <div className="flex items-start gap-3">
                      <div className="flex-shrink-0 w-8 h-8 rounded-lg bg-indigo-500/20 flex items-center justify-center">
                        <span className="font-mono font-bold text-indigo-300 text-sm">
                          {index + 1}
                        </span>
                      </div>
                      <div className="flex-1 min-w-0">
                        <div className="flex items-center gap-2 mb-2 flex-wrap">
                          <h4 className="font-medium text-zinc-100 truncate">{result.title}</h4>
                          <Badge variant="default" size="sm" className="font-mono">
                            § {result.clause_path}
                          </Badge>
                          <Badge variant="info" size="sm" className="font-mono">
                            {result.doc_type}
                          </Badge>
                          <Badge variant="citation" size="sm" className="font-mono">
                            {result.score.toFixed(3)}
                          </Badge>
                        </div>
                        <div className="text-sm text-zinc-300 mb-3 line-clamp-2">
                          {parseMarkdownHighlights(result.snippet)}
                        </div>
                        <details className="group-open:block hidden">
                          <summary className="cursor-pointer text-xs text-zinc-500 hover:text-zinc-300 font-mono flex items-center gap-1">
                            Show full chunk text
                            <ChevronDown className="h-3 w-3 transition-transform group-open:rotate-180" />
                          </summary>
                          <div className="mt-2 p-3 bg-zinc-950/50 border border-white/5 rounded-lg text-xs text-zinc-300 font-mono whitespace-pre-wrap max-h-64 overflow-auto">
                            {result.text}
                          </div>
                        </details>
                      </div>
                    </div>
                  </motion.div>
                ))}
              </AnimatePresence>
            </div>
          </ScrollArea>
        )}
      </div>
    </div>
  );
}