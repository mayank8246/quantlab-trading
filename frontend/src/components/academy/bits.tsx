"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { BookOpen, CheckCircle2, Clock } from "lucide-react";
import { cn } from "@/lib/utils";
import { CATEGORY_LABEL, LEVEL_LABEL, type CourseCard } from "@/lib/academy";
import { Card } from "@/components/ui/primitives";

export function ProgressBar({ value, label }: { value: number; label?: string }) {
  const v = Math.max(0, Math.min(100, value));
  return (
    <div>
      <div role="progressbar" aria-valuenow={Math.round(v)} aria-valuemin={0} aria-valuemax={100} aria-label={label ?? "Progress"} className="h-1.5 overflow-hidden rounded-full bg-panel2"><div className="h-full rounded-full bg-gold transition-all" style={{ width: `${v}%` }} /></div>
    </div>
  );
}

const LV = { beginner: "bg-up/15 text-up", intermediate: "bg-info/15 text-info", advanced: "bg-violet/15 text-violet" } as const;
export function LevelBadge({ level }: { level: keyof typeof LV }) { return <span className={cn("rounded px-1.5 py-0.5 text-[10px] font-medium", LV[level])}>{LEVEL_LABEL[level]}</span>; }

export function CourseCardView({ c }: { c: CourseCard }) {
  return (
    <Link href={`/academy/courses/${c.slug}`} className="block focus-visible:outline-none">
      <Card className="h-full p-4 transition-colors hover:border-gold/60">
        <div className="mb-2 flex items-center justify-between gap-2"><span className="text-[11px] text-muted">{CATEGORY_LABEL[c.category] ?? c.category}</span><LevelBadge level={c.level} /></div>
        <h3 className="text-sm font-semibold">{c.title}{!c.is_published && <span className="ml-2 rounded bg-amber/15 px-1.5 py-0.5 text-[10px] text-amber">draft</span>}</h3>
        <p className="mt-1 line-clamp-2 text-xs text-muted">{c.summary}</p>
        <div className="mt-3 flex items-center gap-3 text-[11px] text-muted"><span className="flex items-center gap-1"><BookOpen className="size-3" aria-hidden />{c.n_lessons} lessons</span><span className="flex items-center gap-1"><Clock className="size-3" aria-hidden />{c.est_minutes} min</span>{c.has_certificate && <span className="flex items-center gap-1 text-up"><CheckCircle2 className="size-3" aria-hidden />Certificate</span>}</div>
        {c.enrolled && <div className="mt-3"><ProgressBar value={c.progress_percent} label={`${c.title} progress`} /><p className="mt-1 text-[11px] text-muted">{c.n_completed}/{c.n_lessons} complete · {Math.round(c.progress_percent)}%</p></div>}
      </Card>
    </Link>
  );
}

const ITEMS: [string, string][] = [["/academy", "Home"], ["/academy/courses", "Courses"], ["/academy/trading-styles", "Trading styles"], ["/academy/technical-analysis", "Technical analysis"], ["/academy/investing", "Investing"], ["/academy/derivatives", "Derivatives"], ["/academy/quant-finance", "Quant finance"], ["/academy/practice-lab", "Practice lab"], ["/academy/progress", "Progress"], ["/academy/saved-lessons", "Saved"]];

export function SubNav() {
  const path = usePathname();
  return (
    <nav aria-label="Academy" className="mb-4 flex flex-wrap gap-1 border-b border-line pb-2">
      {ITEMS.map(([h, l]) => <Link key={h} href={h} aria-current={path === h ? "page" : undefined} className={cn("rounded-md px-2.5 py-1 text-xs", path === h ? "bg-gold/10 text-gold" : "text-muted hover:bg-panel2 hover:text-fg")}>{l}</Link>)}
    </nav>
  );
}
