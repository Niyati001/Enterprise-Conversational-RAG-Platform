"use client";

import { HTMLAttributes, forwardRef } from "react";
import { cn } from "@/lib/utils";

interface BadgeProps extends HTMLAttributes<HTMLSpanElement> {
  variant?: "default" | "success" | "warning" | "danger" | "info" | "citation";
  size?: "sm" | "md";
}

export const Badge = forwardRef<HTMLSpanElement, BadgeProps>(
  ({ className, variant = "default", size = "md", children, ...props }, ref) => {
    const variants = {
      default: "bg-zinc-800 text-zinc-300 border border-white/10",
      success: "bg-emerald-500/20 text-emerald-400 border border-emerald-500/30",
      warning: "bg-amber-500/20 text-amber-400 border border-amber-500/30",
      danger: "bg-red-500/20 text-red-400 border border-red-500/30",
      info: "bg-cyan-500/20 text-cyan-400 border border-cyan-500/30",
      citation: "bg-indigo-500/30 text-indigo-100 border border-indigo-500/40 shadow-sm shadow-indigo-500/10",
    };

    const sizes = {
      sm: "px-2 py-0.5 text-xs",
      md: "px-2.5 py-1 text-xs",
    };

    return (
      <span
        ref={ref}
        className={cn(
          "inline-flex items-center font-mono font-medium rounded border",
          variants[variant],
          sizes[size],
          className
        )}
        {...props}
      >
        {children}
      </span>
    );
  }
);

Badge.displayName = "Badge";