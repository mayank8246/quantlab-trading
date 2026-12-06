"use client";
import * as React from "react";
import { cn } from "@/lib/utils";
import { AlertTriangle, Inbox, Loader2 } from "lucide-react";

type BtnProps = React.ButtonHTMLAttributes<HTMLButtonElement> & { variant?: "primary" | "ghost" | "danger" | "outline"; size?: "sm" | "md"; loading?: boolean };
export function Button({ variant = "primary", size = "md", loading, className, children, disabled, ...p }: BtnProps) {
  const v = {
    primary: "bg-gold text-[#04140c] hover:bg-[#3ad592] font-medium",
    outline: "border border-line text-fg hover:bg-panel2",
    ghost: "text-muted hover:text-fg hover:bg-panel2",
    danger: "bg-down/90 text-white hover:bg-down",
  }[variant];
  return (
    <button {...p} disabled={disabled || loading} className={cn("inline-flex items-center justify-center gap-2 rounded-md transition-colors disabled:opacity-50 disabled:cursor-not-allowed", size === "sm" ? "px-2.5 py-1 text-xs" : "px-3.5 py-2 text-sm", v, className)}>
      {loading && <Loader2 className="size-4 animate-spin" aria-hidden />}
      {children}
    </button>
  );
}

export function Card({ className, ...p }: React.HTMLAttributes<HTMLDivElement>) {
  return <div {...p} className={cn("rounded-xl border border-line bg-panel", className)} />;
}
export function CardHeader({ title, sub, right }: { title: React.ReactNode; sub?: React.ReactNode; right?: React.ReactNode }) {
  return (
    <div className="flex items-start justify-between gap-3 border-b border-line px-4 py-3">
      <div><h3 className="text-sm font-semibold">{title}</h3>{sub && <p className="mt-0.5 text-xs text-muted">{sub}</p>}</div>
      {right}
    </div>
  );
}

const field = "w-full rounded-md border border-line bg-bg px-3 py-2 text-sm text-fg placeholder:text-muted/70 focus:border-gold focus:outline-none disabled:opacity-50";
export const Input = React.forwardRef<HTMLInputElement, React.InputHTMLAttributes<HTMLInputElement>>(function Input({ className, ...p }, ref) {
  return <input ref={ref} {...p} className={cn(field, className)} />;
});
export const Select = React.forwardRef<HTMLSelectElement, React.SelectHTMLAttributes<HTMLSelectElement>>(function Select({ className, ...p }, ref) {
  return <select ref={ref} {...p} className={cn(field, className)} />;
});
export const Textarea = React.forwardRef<HTMLTextAreaElement, React.TextareaHTMLAttributes<HTMLTextAreaElement>>(function Textarea({ className, ...p }, ref) {
  return <textarea ref={ref} {...p} className={cn(field, "min-h-20", className)} />;
});
export function Field({ label, error, hint, children }: { label: string; error?: string; hint?: string; children: React.ReactNode }) {
  return (
    <label className="block space-y-1.5">
      <span className="text-xs font-medium text-muted">{label}</span>
      {children}
      {hint && !error && <span className="block text-[11px] text-muted/80">{hint}</span>}
      {error && <span role="alert" className="block text-xs text-down">{error}</span>}
    </label>
  );
}

export function Skeleton({ className }: { className?: string }) { return <div className={cn("skeleton", className)} aria-hidden />; }
export function PageSkeleton() {
  return (
    <div className="space-y-4" role="status" aria-label="Loading">
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">{Array.from({ length: 4 }, (_, i) => <Skeleton key={i} className="h-24" />)}</div>
      <Skeleton className="h-72" />
    </div>
  );
}
export function EmptyState({ title, text, action }: { title: string; text?: string; action?: React.ReactNode }) {
  return (
    <div className="flex flex-col items-center justify-center gap-2 px-4 py-12 text-center">
      <Inbox className="size-8 text-muted" aria-hidden />
      <p className="text-sm font-medium">{title}</p>
      {text && <p className="max-w-md text-xs text-muted">{text}</p>}
      {action}
    </div>
  );
}
export function ErrorState({ error, retry }: { error: unknown; retry?: () => void }) {
  const msg = error instanceof Error ? error.message : "Something went wrong";
  return (
    <div role="alert" className="flex flex-col items-center gap-2 rounded-lg border border-down/40 bg-down/5 px-4 py-8 text-center">
      <AlertTriangle className="size-6 text-down" aria-hidden />
      <p className="text-sm">{msg}</p>
      {retry && <Button variant="outline" size="sm" onClick={retry}>Try again</Button>}
    </div>
  );
}

const FRESH: Record<string, string> = { demo: "border-amber/50 text-amber bg-amber/10", historical: "border-info/40 text-info bg-info/10", delayed: "border-line text-muted", live: "border-up/50 text-up bg-up/10" };
export function FreshnessBadge({ value }: { value?: string | null }) {
  if (!value) return null;
  return <span className={cn("whitespace-nowrap rounded border px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide", FRESH[value] ?? FRESH.delayed)}>{value === "demo" ? "demo · simulated" : value}</span>;
}

export function Notice({ children, tone = "gold" }: { children: React.ReactNode; tone?: "gold" | "muted" }) {
  return <div className={cn("rounded-md border px-3 py-2 text-xs", tone === "gold" ? "border-amber/30 bg-amber/5 text-amber" : "border-line text-muted")}>{children}</div>;
}

export function Stat({ label, value, sub, tone }: { label: string; value: React.ReactNode; sub?: React.ReactNode; tone?: string }) {
  return (
    <Card className="p-4">
      <p className="text-xs text-muted">{label}</p>
      <p className={cn("num mt-1 text-xl font-semibold", tone)}>{value}</p>
      {sub && <p className="mt-0.5 text-[11px] text-muted">{sub}</p>}
    </Card>
  );
}

export function Table({ head, children, className }: { head: string[]; children: React.ReactNode; className?: string }) {
  return (
    <div className={cn("overflow-x-auto", className)}>
      <table className="w-full text-sm">
        <thead><tr className="border-b border-line text-left text-xs text-muted">{head.map((h, i) => <th key={h} className={cn("px-4 py-2 font-medium", i > 0 && "text-right")}>{h}</th>)}</tr></thead>
        <tbody className="divide-y divide-line/60 [&_td]:px-4 [&_td]:py-2 [&_td:not(:first-child)]:text-right [&_td]:num">{children}</tbody>
      </table>
    </div>
  );
}
