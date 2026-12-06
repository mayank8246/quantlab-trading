import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export const cn = (...i: ClassValue[]) => twMerge(clsx(i));

export const pct = (v: number | null | undefined, d = 2) => (v == null || Number.isNaN(v) ? "n/a" : `${(v * 100).toFixed(d)}%`);
export const num = (v: number | null | undefined, d = 2) => (v == null || Number.isNaN(v) ? "n/a" : v.toLocaleString("en-IN", { minimumFractionDigits: d, maximumFractionDigits: d }));
export const money = (v: number | null | undefined, cur = "INR") =>
  v == null ? "n/a" : new Intl.NumberFormat("en-IN", { style: "currency", currency: cur, maximumFractionDigits: 0 }).format(v);
export const tone = (v: number | null | undefined) => (v == null ? "" : v > 0 ? "text-up" : v < 0 ? "text-down" : "");
export const dateStr = (s: string | null | undefined) => (s ? new Date(s).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: s.length > 10 ? "short" : undefined }) : "n/a");
