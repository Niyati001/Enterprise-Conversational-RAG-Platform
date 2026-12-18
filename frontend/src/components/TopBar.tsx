"use client";

import { useState, useRef, useEffect } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { Brain, Wifi, WifiOff, ChevronDown } from "lucide-react";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/Button";
import { Input } from "@/components/ui/Input";
import { Select } from "@/components/ui/Select";
import { SegmentedControl } from "@/components/ui/SegmentedControl";
import { Badge } from "@/components/ui/Badge";
import { useHealth } from "@/hooks/useHealth";
import type { SearchMode } from "@/lib/api";

const DEFAULT_TENANT_ID = "11111111-1111-1111-1111-111111111111";

const TENANT_PRESETS = [
  { value: DEFAULT_TENANT_ID, label: "Tenant A (Demo)" },
  { value: "22222222-2222-2222-2222-222222222222", label: "Tenant B (Demo)" },
];

const MODE_OPTIONS = [
  { value: "hybrid", label: "Hybrid" },
  { value: "fts", label: "FTS" },
  { value: "vector", label: "Vector" },
];

interface TopBarProps {
  tenantId: string;
  onTenantChange: (id: string) => void;
  mode: SearchMode;
  onModeChange: (mode: SearchMode) => void;
}

export function TopBar({ tenantId, onTenantChange, mode, onModeChange }: TopBarProps) {
  const { isConnected, isLoading } = useHealth();
  const [showTenantDropdown, setShowTenantDropdown] = useState(false);
  const dropdownRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    function handleClickOutside(event: MouseEvent) {
      if (dropdownRef.current && !dropdownRef.current.contains(event.target as Node)) {
        setShowTenantDropdown(false);
      }
    }
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, []);

  const handleTenantSelect = (value: string) => {
    onTenantChange(value);
    setShowTenantDropdown(false);
  };

  const handleCustomTenantSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const value = inputRef.current?.value.trim();
    if (value) {
      onTenantChange(value);
      setShowTenantDropdown(false);
    }
  };

  return (
    <header className="h-14 border-b border-white/10 bg-zinc-950/80 backdrop-blur-sm sticky top-0 z-40">
      <div className="h-full max-w-screen-2xl mx-auto px-4 flex items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <motion.div
            initial={{ opacity: 0, scale: 0.8 }}
            animate={{ opacity: 1, scale: 1 }}
            transition={{ type: "spring", stiffness: 300, damping: 20 }}
            className="flex items-center gap-2"
          >
            <Brain className="h-5 w-5 text-indigo-400" />
            <span className="font-semibold text-zinc-100 tracking-tight">RegIntel</span>
          </motion.div>

          <div className="hidden sm:flex items-center gap-2 px-2 py-1 bg-zinc-900/50 border border-white/10 rounded-lg">
            {isLoading ? (
              <motion.span
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                className="flex items-center gap-1.5 text-xs text-zinc-400"
              >
                <motion.div
                  className="w-1.5 h-1.5 bg-zinc-500 rounded-full"
                  animate={{ scale: [1, 1.2, 1] }}
                  transition={{ duration: 0.6, repeat: Infinity, ease: "easeInOut" }}
                />
                <span>Connecting...</span>
              </motion.span>
            ) : (
              <span className="flex items-center gap-1.5 text-xs">
                <Badge variant={isConnected ? "success" : "danger"} size="sm">
                  {isConnected ? (
                    <>
                      <Wifi className="h-3 w-3 mr-1" />
                      Connected
                    </>
                  ) : (
                    <>
                      <WifiOff className="h-3 w-3 mr-1" />
                      Offline
                    </>
                  )}
                </Badge>
                <span className="text-zinc-400">•</span>
                <span className="text-zinc-300">Tenant-scoped retrieval</span>
              </span>
            )}
          </div>
        </div>

        <div className="flex-1 max-w-md mx-4 hidden md:flex">
          <div className="relative" ref={dropdownRef}>
            <button
              type="button"
              onClick={() => setShowTenantDropdown(!showTenantDropdown)}
              className={cn(
                "w-full flex items-center justify-between gap-2 px-3 py-2 bg-zinc-900/50 border border-white/10 rounded-lg",
                "text-sm text-zinc-300 hover:border-white/20 hover:text-zinc-100",
                "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500/50",
                "transition-colors duration-200"
              )}
              aria-haspopup="listbox"
              aria-expanded={showTenantDropdown}
            >
              <span className="font-mono truncate max-w-[160px]">
                {TENANT_PRESETS.find((p) => p.value === tenantId)?.label || tenantId}
              </span>
              <ChevronDown
                className={cn(
                  "h-4 w-4 text-zinc-400 transition-transform duration-200",
                  showTenantDropdown && "rotate-180"
                )}
              />
            </button>

            <AnimatePresence>
              {showTenantDropdown && (
                <motion.div
                  initial={{ opacity: 0, y: -8 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0, y: -8 }}
                  transition={{ duration: 0.15 }}
                  className="absolute top-full left-0 right-0 mt-1.5 bg-zinc-950 border border-white/10 rounded-lg shadow-lg overflow-hidden z-50"
                >
                  <div className="p-1">
                    {TENANT_PRESETS.map((preset) => (
                      <button
                        key={preset.value}
                        type="button"
                        onClick={() => handleTenantSelect(preset.value)}
                        className={cn(
                          "w-full flex items-center gap-2 px-3 py-2 text-sm rounded-lg",
                          "hover:bg-white/5 transition-colors",
                          tenantId === preset.value
                            ? "bg-indigo-500/20 text-indigo-100"
                            : "text-zinc-300"
                        )}
                      >
                        <span className="font-mono text-xs opacity-70">{preset.value.slice(0, 8)}…</span>
                        <span>{preset.label}</span>
                        {tenantId === preset.value && (
                          <span className="ml-auto text-indigo-400">✓</span>
                        )}
                      </button>
                    ))}
                    <hr className="my-1 border-white/10" />
                    <form onSubmit={handleCustomTenantSubmit} className="p-1">
                      <Input
                        ref={inputRef}
                        placeholder="Custom tenant UUID…"
                        className="text-xs py-1.5"
                        autoFocus
                      />
                    </form>
                  </div>
                </motion.div>
              )}
            </AnimatePresence>
          </div>
        </div>

        <div className="flex items-center gap-3">
          <SegmentedControl
            options={MODE_OPTIONS}
            value={mode}
            onChange={(value) => onModeChange(value as SearchMode)}
            className="hidden sm:block"
          />
        </div>
      </div>
    </header>
  );
}