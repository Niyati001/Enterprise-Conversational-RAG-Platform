"use client";

import { SelectHTMLAttributes, forwardRef, ChangeEvent } from "react";
import { cn } from "@/lib/utils";

interface SelectOption {
  value: string;
  label: string;
}

interface SelectProps extends Omit<SelectHTMLAttributes<HTMLSelectElement>, "onChange"> {
  label?: string;
  options: SelectOption[];
  placeholder?: string;
  error?: string;
  onChange?: (value: string) => void;
}

export const Select = forwardRef<HTMLSelectElement, SelectProps>(
  ({ className, label, options, placeholder, error, id, onChange, ...props }, ref) => {
    const selectId = id || label?.toLowerCase().replace(/\s+/g, "-");

    return (
      <div className="w-full">
        {label && (
          <label
            htmlFor={selectId}
            className="block text-xs font-medium text-zinc-400 mb-1.5"
          >
            {label}
          </label>
        )}
        <select
          ref={ref}
          id={selectId}
          className={cn(
            "w-full bg-zinc-950/50 border border-white/10 rounded-lg px-3 py-2 text-zinc-100 transition-all duration-200 appearance-none",
            "focus:outline-none focus:ring-2 focus:ring-indigo-500/50 focus:border-transparent",
            "disabled:opacity-50 disabled:cursor-not-allowed",
            "hover:border-white/20",
            error && "border-red-500/50 focus:ring-red-500/50",
            className
          )}
          aria-invalid={error ? "true" : "false"}
          onChange={(e: ChangeEvent<HTMLSelectElement>) => {
            onChange?.(e.target.value);
          }}
          {...props}
        >
          {placeholder && (
            <option value="" disabled>
              {placeholder}
            </option>
          )}
          {options.map((option) => (
            <option key={option.value} value={option.value}>
              {option.label}
            </option>
          ))}
        </select>
        {error && (
          <p id={`${selectId}-error`} className="mt-1.5 text-xs text-red-400">
            {error}
          </p>
        )}
      </div>
    );
  }
);

Select.displayName = "Select";