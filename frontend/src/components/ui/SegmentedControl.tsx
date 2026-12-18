"use client";

import { useState, useEffect } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { cn } from "@/lib/utils";

interface SegmentedControlOption {
  value: string;
  label: string;
  icon?: React.ReactNode;
}

interface SegmentedControlProps {
  options: SegmentedControlOption[];
  value: string;
  onChange: (value: string) => void;
  className?: string;
}

export function SegmentedControl({
  options,
  value,
  onChange,
  className,
}: SegmentedControlProps) {
  const [activeIndex, setActiveIndex] = useState(
    options.findIndex((o) => o.value === value)
  );

  useEffect(() => {
    setActiveIndex(options.findIndex((o) => o.value === value));
  }, [value, options]);

  return (
    <div
      className={cn(
        "relative inline-flex items-center p-1 bg-zinc-950/50 border border-white/10 rounded-lg",
        className
      )}
    >
      <AnimatePresence mode="wait">
        <motion.div
          key={activeIndex}
          layoutId="segment-indicator"
          className="absolute inset-0.5 bg-indigo-600/50 rounded-md shadow-sm shadow-indigo-500/20 transition-all duration-300"
          initial={false}
          transition={{ type: "spring", stiffness: 300, damping: 30 }}
        />
      </AnimatePresence>
      <div className="relative flex items-center gap-1">
        {options.map((option, index) => (
          <button
            key={option.value}
            type="button"
            onClick={() => onChange(option.value)}
            className={cn(
              "relative z-10 flex items-center gap-1.5 px-3 py-1.5 text-sm font-medium rounded-md transition-colors duration-200",
              "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500/50 focus-visible:ring-offset-2 focus-visible:ring-offset-zinc-950",
              value === option.value
                ? "text-white"
                : "text-zinc-400 hover:text-zinc-200"
            )}
            aria-pressed={value === option.value}
          >
            {option.icon}
            {option.label}
          </button>
        ))}
      </div>
    </div>
  );
}