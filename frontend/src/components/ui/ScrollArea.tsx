"use client";

import { HTMLAttributes, forwardRef, useImperativeHandle, useRef } from "react";
import { cn } from "@/lib/utils";

interface ScrollAreaHandle {
  scrollToBottom: () => void;
  scrollToTop: () => void;
}

interface ScrollAreaProps extends HTMLAttributes<HTMLDivElement> {}

export const ScrollArea = forwardRef<ScrollAreaHandle, ScrollAreaProps>(
  ({ className, children, ...props }, ref ) => {
    const scrollRef = useRef<HTMLDivElement>(null);

    useImperativeHandle(ref, () => ({
      scrollToBottom: () => {
        if (scrollRef.current) {
          scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
        }
      },
      scrollToTop: () => {
        if (scrollRef.current) {
          scrollRef.current.scrollTop = 0;
        }
      },
    }));

    return (
      <div
        ref={scrollRef}
        className={cn(
          "overflow-y-auto scrollbar-thin scrollbar-track-zinc-900 scrollbar-thumb-zinc-700 hover:scrollbar-thumb-zinc-600",
          className
        )}
        {...props}
      >
        {children}
      </div>
    );
  }
);

ScrollArea.displayName = "ScrollArea";