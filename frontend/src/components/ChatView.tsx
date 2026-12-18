"use client";

import { useState, useRef, useEffect, useCallback } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { Send, Loader2, Copy, Check, FileText } from "lucide-react";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/Button";
import { ScrollArea } from "@/components/ui/ScrollArea";
import { Badge } from "@/components/ui/Badge";
import { parseMarkdownHighlights } from "@/lib/utils";
import { streamAskQuestion, type SSEEvent, type AskRequest, type Citation } from "@/lib/api";

interface ChatViewProps {
  tenantId: string;
  mode: "fts" | "vector" | "hybrid";
  onCitationClick: (index: number) => void;
  activeCitationIndex: number | null;
  citations: Citation[];
  onNewInquiry: () => void;
  onAddToHistory: (query: string) => void;
}

interface StreamingState {
  isStreaming: boolean;
  answer: string;
  citations: Citation[];
  insufficientEvidence: boolean;
  error: string | null;
}

export function ChatView({
  tenantId,
  mode,
  onCitationClick,
  activeCitationIndex,
  citations,
  onNewInquiry,
  onAddToHistory,
}: ChatViewProps) {
  const [inputValue, setInputValue] = useState("");
  const [history, setHistory] = useState<
    Array<{
      id: string;
      role: "user" | "assistant";
      content: string;
      citations?: Citation[];
      insufficientEvidence?: boolean;
    }>
  >([]);
  const [streamingState, setStreamingState] = useState<StreamingState>({
    isStreaming: false,
    answer: "",
    citations: [],
    insufficientEvidence: false,
    error: null,
  });
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  const scrollToBottom = useCallback(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, []);

  useEffect(() => {
    scrollToBottom();
  }, [history, streamingState.answer, streamingState.isStreaming, scrollToBottom]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    const question = inputValue.trim();
    if (!question || streamingState.isStreaming) return;

    const userMessage = {
      id: crypto.randomUUID(),
      role: "user" as const,
      content: question,
    };

    setHistory((prev) => [...prev, userMessage]);
    onAddToHistory(question);
    setInputValue("");

    setStreamingState({
      isStreaming: true,
      answer: "",
      citations: [],
      insufficientEvidence: false,
      error: null,
    });

    const request: AskRequest = {
      tenant_id: tenantId,
      question,
      limit: 5,
      mode,
      stream: true,
    };

    try {
      for await (const event of streamAskQuestion(request)) {
        if (event.type === "citations") {
          setStreamingState((prev) => ({
            ...prev,
            citations: event.data as Citation[],
          }));
        } else if (event.type === "token") {
          setStreamingState((prev) => ({
            ...prev,
            answer: prev.answer + (event.data as string),
          }));
        } else if (event.type === "done") {
          setStreamingState((streamingPrev) => {
            const finalState = { ...streamingPrev, isStreaming: false };
            setHistory((historyPrev) => [
              ...historyPrev,
              {
                id: crypto.randomUUID(),
                role: "assistant",
                content: finalState.answer,
                citations: finalState.citations,
                insufficientEvidence: finalState.insufficientEvidence,
              },
            ]);
            return finalState;
          });
        } else if (event.type === "error") {
          setStreamingState((prev) => ({
            ...prev,
            isStreaming: false,
            error: (event.data as { detail?: string })?.detail || "An error occurred",
          }));
        }
      }
    } catch (error) {
      setStreamingState((prev) => ({
        ...prev,
        isStreaming: false,
        error: error instanceof Error ? error.message : "Failed to get response",
      }));
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSubmit(e);
    }
  };

  const formatAnswerWithCitations = (answer: string, citations: Citation[]) => {
    const parts = answer.split(/(\[\d+\])/);
    return parts.map((part) => {
      const match = part.match(/^\[(\d+)\]$/);
      if (match) {
        const index = parseInt(match[1], 10);
        const isActive = activeCitationIndex === index - 1;
        return (
          <motion.span
            key={part}
            whileHover={{ scale: 1.1 }}
            whileTap={{ scale: 0.95 }}
            onClick={() => onCitationClick(index - 1)}
            className={cn(
              "inline-flex items-center px-1.5 py-0.5 rounded font-mono font-medium text-xs cursor-pointer transition-all duration-200",
              "bg-indigo-500/30 text-indigo-100 border border-indigo-500/40",
              "hover:bg-indigo-500/50 hover:border-indigo-500",
              isActive && "ring-2 ring-indigo-500/50 scale-110"
            )}
          >
            [{index}]
          </motion.span>
        );
      }
      return <span key={part}>{part}</span>;
    });
  };

  const copyToClipboard = async (text: string) => {
    await navigator.clipboard.writeText(text);
  };

  return (
    <div className="flex flex-col h-full bg-zinc-950/50">
      {history.length === 0 && !streamingState.isStreaming && (
        <motion.div
          initial={{ opacity: 0, y: 20 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.5 }}
          className="flex-1 flex flex-col items-center justify-center p-8 text-center"
        >
          <div className="relative mb-8">
            <motion.div
              animate={{
                scale: [1, 1.02, 1],
                borderColor: ["rgba(99, 102, 241, 0.2)", "rgba(34, 211, 233, 0.4)", "rgba(99, 102, 241, 0.2)"],
              }}
              transition={{ duration: 3, repeat: Infinity, ease: "easeInOut" }}
              className="w-24 h-24 rounded-full border-2 bg-gradient-to-br from-indigo-500/10 to-cyan-500/10 flex items-center justify-center"
            >
              <Brain className="h-12 w-12 text-indigo-400" />
            </motion.div>
          </div>
          <h1 className="text-3xl font-semibold text-zinc-100 mb-3 tracking-tight">
            Ask your regulatory corpus. Verify every claim.
          </h1>
          <p className="text-zinc-400 mb-10 max-w-md">
            Grounded answers with inline citations. Tenant isolation enforced.
            Hybrid RRF retrieval with streaming responses.
          </p>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 max-w-2xl">
            {[
              {
                title: "Grounded Citations",
                desc: "Every claim cites [1], [2] sources",
                icon: <FileText className="h-5 w-5" />,
              },
              {
                title: "Tenant Isolation",
                desc: "Strict data separation by tenant",
                icon: <Shield className="h-5 w-5" />,
              },
              {
                title: "Hybrid Search",
                desc: "FTS + Vector with RRF fusion",
                icon: <Zap className="h-5 w-5" />,
              },
            ].map((card, i) => (
              <motion.button
                key={i}
                onClick={onNewInquiry}
                initial={{ opacity: 0, y: 20 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: 0.3 + i * 0.1, duration: 0.3 }}
                className="p-4 bg-zinc-900/50 border border-white/10 rounded-xl hover:border-indigo-500/30 hover:bg-zinc-900/80 transition-all text-left group"
              >
                <div className="text-indigo-400 mb-2 group-hover:text-cyan-400 transition-colors">
                  {card.icon}
                </div>
                <h3 className="font-medium text-zinc-100 mb-1">{card.title}</h3>
                <p className="text-xs text-zinc-400">{card.desc}</p>
              </motion.button>
            ))}
          </div>
        </motion.div>
      )}

      <div className="flex-1 overflow-hidden">
        <ScrollArea className="h-full">
          <div className="p-4 space-y-6">
            {history.map((message) => (
              <motion.div
                key={message.id}
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                className={cn(
                  "flex gap-3",
                  message.role === "user" && "justify-end"
                )}
              >
                {message.role === "assistant" && (
                  <div className="w-8 h-8 rounded-full bg-indigo-500/20 flex items-center justify-center flex-shrink-0">
                    <Brain className="h-5 w-5 text-indigo-400" />
                  </div>
                )}
                <div
                  className={cn(
                    "max-w-[70%] rounded-2xl px-4 py-3",
                    message.role === "user"
                      ? "bg-indigo-600 text-white rounded-tr-sm"
                      : "bg-zinc-900/50 border border-white/10 rounded-tl-sm"
                  )}
                >
                  {message.role === "user" ? (
                    <p className="text-sm">{message.content}</p>
                  ) : (
                    <div className="text-sm text-zinc-300">
                      {formatAnswerWithCitations(message.content, message.citations || [])}
                      {message.insufficientEvidence && (
                        <motion.div
                          initial={{ opacity: 0, y: -10 }}
                          animate={{ opacity: 1, y: 0 }}
                          className="mt-3 p-3 bg-amber-500/10 border border-amber-500/30 rounded-lg"
                        >
                          <div className="flex items-center gap-2 text-amber-400">
                            <svg
                              className="h-5 w-5 flex-shrink-0"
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
                            <span className="text-sm font-medium">Insufficient Evidence — Refused to Hallucinate</span>
                          </div>
                          <p className="mt-1 text-xs text-amber-300">
                            No relevant documents found for this query in the current tenant scope.
                            The system enforces grounding and returns this explicit refusal.
                          </p>
                        </motion.div>
                      )}
                    </div>
                  )}
                </div>
                {message.role === "user" && (
                  <div className="w-8 h-8 rounded-full bg-zinc-800 flex items-center justify-center flex-shrink-0">
                    <User className="h-5 w-5 text-zinc-400" />
                  </div>
                )}
              </motion.div>
            ))}

            {streamingState.isStreaming && (
              <motion.div
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                className="flex gap-3"
              >
                <div className="w-8 h-8 rounded-full bg-indigo-500/20 flex items-center justify-center flex-shrink-0">
                  <motion.div
                    animate={{ scale: [1, 1.1, 1] }}
                    transition={{ duration: 1, repeat: Infinity }}
                    className="w-5 h-5 text-indigo-400"
                  >
                    <Loader2 className="h-5 w-5 animate-spin" />
                  </motion.div>
                </div>
                <div className="max-w-[70%] bg-zinc-900/50 border border-white/10 rounded-2xl rounded-tl-sm px-4 py-3">
                  <div className="text-sm text-zinc-300 min-h-[1.5em]">
                    {formatAnswerWithCitations(
                      streamingState.answer,
                      streamingState.citations
                    )}
                    <motion.span
                      animate={{ opacity: [1, 0.5, 1] }}
                      transition={{ duration: 0.8, repeat: Infinity }}
                      className="text-indigo-400"
                    >
                      ▋
                    </motion.span>
                  </div>
                </div>
              </motion.div>
            )}

            {streamingState.error && (
              <motion.div
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                className="flex justify-center"
              >
                <div className="max-w-[70%] p-4 bg-red-500/10 border border-red-500/30 rounded-xl text-red-400 text-sm">
                  Error: {streamingState.error}
                </div>
              </motion.div>
            )}

            <div ref={messagesEndRef} />
          </div>
        </ScrollArea>
      </div>

      <form onSubmit={handleSubmit} className="p-4 border-t border-white/10">
        <div className="relative max-w-3xl mx-auto">
          <textarea
            ref={textareaRef}
            value={inputValue}
            onChange={(e) => setInputValue(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Ask a regulatory question… (⌘Enter to send)"
            disabled={streamingState.isStreaming}
            rows={1}
            className={cn(
              "w-full bg-zinc-900/50 border border-white/10 rounded-xl px-4 py-3 pr-12 text-zinc-100 placeholder:text-zinc-500",
              "focus:outline-none focus:ring-2 focus:ring-indigo-500/50 focus:border-transparent",
              "resize-none transition-colors",
              "disabled:opacity-50 disabled:cursor-not-allowed",
              streamingState.isStreaming && "opacity-50"
            )}
            style={{
              minHeight: "48px",
              maxHeight: "160px",
            }}
          />
          <Button
            type="submit"
            variant="primary"
            size="sm"
            loading={streamingState.isStreaming}
            disabled={!inputValue.trim() || streamingState.isStreaming}
            className="absolute right-2 bottom-2"
            aria-label="Send message"
          >
            <Send className="h-4 w-4" />
          </Button>
        </div>
        <p className="mt-2 text-center text-xs text-zinc-500">
          Press <kbd className="px-1.5 py-0.5 bg-zinc-800 rounded font-mono">⌘Enter</kbd>
          to send, <kbd className="px-1.5 py-0.5 bg-zinc-800 rounded font-mono">Shift+Enter</kbd>
          for new line
        </p>
      </form>
    </div>
  );
}

function User({ className }: { className?: string }) {
  return (
    <svg
      className={className}
      fill="none"
      stroke="currentColor"
      viewBox="0 0 24 24"
    >
      <path
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth={2}
        d="M16 7a4 4 0 11-8 0 4 4 0 018 0zM12 14a7 7 0 00-7 7h14a7 7 0 00-7-7z"
      />
    </svg>
  );
}

function Brain({ className }: { className?: string }) {
  return (
    <svg
      className={className}
      fill="none"
      stroke="currentColor"
      viewBox="0 0 24 24"
    >
      <path
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth={2}
        d="M9.663 17h4.673M12 3v1m6.364 1.636l-.707.707M21 12h-1M4 12H3m3.343-5.657l-.707-.707m2.828 9.9a5 5 0 117.072 0l-.548.547A3.374 3.374 0 0014 18.469V19a2 2 0 11-4 0v-.531c0-.895-.356-1.734-.988-2.386l-.548-.547z"
      />
    </svg>
  );
}

function Shield({ className }: { className?: string }) {
  return (
    <svg
      className={className}
      fill="none"
      stroke="currentColor"
      viewBox="0 0 24 24"
    >
      <path
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth={2}
        d="M9 12l2 2 4-4m5.618-4.016A11.955 11.955 0 0112 2.944a11.955 11.955 0 01-8.618 3.04A12.02 12.02 0 003 9c0 5.591 3.824 10.29 9 11.622 5.176-1.332 9-6.03 9-11.622 0-1.042-.133-2.052-.382-3.016z"
      />
    </svg>
  );
}

function Zap({ className }: { className?: string }) {
  return (
    <svg
      className={className}
      fill="none"
      stroke="currentColor"
      viewBox="0 0 24 24"
    >
      <path
        strokeLinecap="round"
        strokeLinejoin="round"
        strokeWidth={2}
        d="M13 10V3L4 14h7v7l9-11h-7z"
      />
    </svg>
  );
}