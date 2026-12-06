"use client";
import { useState } from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowRight, Award, Target } from "lucide-react";
import { errMsg, get, put } from "@/lib/api";
import { CATEGORY_LABEL, LEVEL_LABEL, type Dashboard, type Level } from "@/lib/academy";
import { PageHeader } from "@/components/shell";
import { Button, Card, CardHeader, ErrorState, PageSkeleton, Select, Stat } from "@/components/ui/primitives";
import { useToast } from "@/components/ui/overlay";
import { CourseCardView, ProgressBar } from "@/components/academy/bits";

const SECTIONS: [string, string, string][] = [
  ["/academy/courses", "All courses", "Fundamentals, trading styles, investing, technical analysis, F&O, forex, crypto and quant finance."],
  ["/academy/trading-styles", "10 trading styles", "Intraday to quantitative: how each works, who it suits, and what can go wrong."],
  ["/academy/technical-analysis", "Technical analysis tools", "Candlestick explorer, indicator explorer and chart terminology."],
  ["/academy/investing", "Investing calculators", "Compound growth, SIP, real returns and diversification, with every formula shown."],
  ["/academy/derivatives", "Derivatives (education only)", "Payoff diagrams and option Greeks. No live trading, no recommendations."],
  ["/academy/quant-finance", "Quant finance lab", "Compare rule-based strategies on fictional data, with costs and drawdown."],
  ["/academy/practice-lab", "Practice lab", "Replay fictional prices with a virtual portfolio and challenges. Simulation only."],
];

export default function Page() {
  const toast = useToast();
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["academy", "dashboard"], queryFn: () => get<Dashboard>("/academy/dashboard") });
  const [goal, setGoal] = useState<string | null>(null);
  const setG = useMutation({ mutationFn: (n: number) => put("/academy/goal", { daily_goal_lessons: n }), onSuccess: () => { toast("success", "Daily goal updated"); qc.invalidateQueries({ queryKey: ["academy", "dashboard"] }); }, onError: (e) => toast("error", errMsg(e)) });
  if (q.isLoading) return <PageSkeleton />;
  if (q.isError) return <ErrorState error={q.error} retry={() => q.refetch()} />;
  const d = q.data!, g = d.goal;

  return (
    <>
      <PageHeader title="QUANTLAB Academy" sub="Learn every market. Understand every strategy. Free, educational, with no real-money trading and no advice."
        right={d.is_admin ? <Link href="/academy/admin"><Button variant="outline" size="sm">Manage content</Button></Link> : undefined} />
      <div className="mb-5 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <Stat label="Lessons completed" value={d.totals.lessons_completed} />
        <Stat label="Courses completed" value={`${d.totals.completed_courses} / ${d.totals.courses}`} />
        <Stat label="Average quiz score" value={d.totals.avg_quiz_score != null ? `${d.totals.avg_quiz_score}%` : "n/a"} sub={`${d.totals.quizzes_taken} quizzes taken`} />
        <Stat label="Certificates" value={d.certificates.length} sub="internal, not accredited" />
      </div>

      <div className="mb-5 grid gap-5 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader title="Recommended next lesson" />
          <div className="p-4">{d.recommended ? (
            <div className="flex flex-wrap items-center justify-between gap-3"><div><p className="text-xs text-muted">{d.recommended.reason} · {d.recommended.course_title}</p><p className="mt-1 font-medium">{d.recommended.title}</p></div>
              <Link href={`/academy/lessons/${d.recommended.slug}`}><Button>Continue<ArrowRight className="size-4" aria-hidden /></Button></Link></div>
          ) : <p className="text-sm text-muted">You have completed everything available. Check the practice lab next.</p>}</div>
        </Card>
        <Card>
          <CardHeader title="Daily goal" right={<Target className="size-4 text-muted" aria-hidden />} />
          <div className="space-y-2 p-4">
            <p className="text-sm"><b>{g.completed_today}</b> of {g.daily_goal_lessons} lessons today</p>
            <ProgressBar value={(100 * g.completed_today) / g.daily_goal_lessons} label="Daily goal progress" />
            <div className="flex items-center gap-2"><label htmlFor="goal" className="text-xs text-muted">Goal</label>
              <Select id="goal" className="w-24" value={goal ?? String(g.daily_goal_lessons)} onChange={(e) => { setGoal(e.target.value); setG.mutate(Number(e.target.value)); }}>{[1, 2, 3, 5, 8, 10].map((n) => <option key={n} value={n}>{n}</option>)}</Select></div>
          </div>
        </Card>
      </div>

      {d.in_progress.length > 0 && <><h2 className="mb-2 text-sm font-semibold">Continue learning</h2><div className="mb-6 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">{d.in_progress.map((c) => <CourseCardView key={c.id} c={c} />)}</div></>}

      <h2 className="mb-2 text-sm font-semibold">Explore</h2>
      <div className="mb-6 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">{SECTIONS.map(([h, t, s]) => <Link key={h} href={h}><Card className="h-full p-4 transition-colors hover:border-gold/60"><h3 className="text-sm font-semibold">{t}</h3><p className="mt-1 text-xs text-muted">{s}</p></Card></Link>)}</div>

      <h2 className="mb-2 text-sm font-semibold">Learning paths</h2>
      <div className="grid gap-5 lg:grid-cols-3">
        {(["beginner", "intermediate", "advanced"] as Level[]).map((lv) => (
          <Card key={lv}><CardHeader title={LEVEL_LABEL[lv]} sub={`${d.paths[lv].length} courses`} />
            <ul className="divide-y divide-line">{d.paths[lv].map((c) => <li key={c.id}><Link href={`/academy/courses/${c.slug}`} className="flex items-center justify-between gap-2 px-4 py-2.5 text-sm hover:bg-panel2/50"><span>{c.title}<span className="block text-[11px] text-muted">{CATEGORY_LABEL[c.category]} · {c.n_lessons} lessons</span></span>{c.enrolled && <span className="num text-xs text-muted">{Math.round(c.progress_percent)}%</span>}</Link></li>)}</ul></Card>
        ))}
      </div>
      {d.certificates.length > 0 && <div className="mt-6"><Link href="/academy/progress" className="inline-flex items-center gap-1.5 text-sm text-info hover:underline"><Award className="size-4" aria-hidden />View your {d.certificates.length} certificate(s)</Link></div>}
    </>
  );
}
