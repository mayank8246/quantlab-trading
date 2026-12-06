"use client";
import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { Award, BookCheck, ClipboardCheck } from "lucide-react";
import { get } from "@/lib/api";
import type { Certificate, Dashboard, HistoryEvent } from "@/lib/academy";
import { PageHeader } from "@/components/shell";
import { Card, CardHeader, EmptyState, ErrorState, PageSkeleton, Stat } from "@/components/ui/primitives";
import { CourseCardView } from "@/components/academy/bits";
import { dateStr } from "@/lib/utils";

export default function Page() {
  const dash = useQuery({ queryKey: ["academy", "dashboard"], queryFn: () => get<Dashboard>("/academy/dashboard") });
  const hist = useQuery({ queryKey: ["academy", "history"], queryFn: () => get<HistoryEvent[]>("/academy/history") });
  if (dash.isLoading || hist.isLoading) return <PageSkeleton />;
  if (dash.isError || hist.isError) return <ErrorState error={dash.error ?? hist.error} retry={() => { dash.refetch(); hist.refetch(); }} />;
  const d = dash.data!;
  return (
    <>
      <PageHeader title="My progress" sub="Courses, quiz scores, certificates and your recent learning history." />
      <div className="mb-5 grid gap-3 sm:grid-cols-3"><Stat label="Lessons completed" value={d.totals.lessons_completed} /><Stat label="Average best quiz score" value={d.totals.avg_quiz_score != null ? `${d.totals.avg_quiz_score}%` : "n/a"} /><Stat label="Courses completed" value={d.totals.completed_courses} /></div>
      <h2 className="mb-2 text-sm font-semibold">In progress</h2>
      {d.in_progress.length ? <div className="mb-6 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">{d.in_progress.map((c) => <CourseCardView key={c.id} c={c} />)}</div> : <p className="mb-6 text-sm text-muted">Nothing in progress. <Link href="/academy/courses" className="text-info hover:underline">Browse courses</Link>.</p>}
      <div className="grid gap-5 lg:grid-cols-2">
        <Card><CardHeader title="Certificates" sub="Internal QUANTLAB certificates. Not accredited qualifications." />
          {d.certificates.length === 0 ? <EmptyState title="No certificates yet" text="Finish every lesson and quiz in a course (average ≥ 70%)." /> :
            <ul className="space-y-3 p-4">{d.certificates.map((c: Certificate) => (
              <li key={c.code} className="rounded-lg border border-gold/40 p-3"><div className="flex items-center gap-2 text-sm font-medium"><Award className="size-4 text-gold" aria-hidden />{c.course_title}</div>
                <p className="mt-1 text-xs text-muted">Awarded to {c.holder} · {dateStr(c.issued_at)} · average score {c.score_percent}% · code {c.code}</p><p className="mt-1 text-[11px] text-muted">{c.statement}</p></li>))}</ul>}
        </Card>
        <Card><CardHeader title="Learning history" />
          {hist.data!.length === 0 ? <EmptyState title="No activity yet" /> : <ul className="divide-y divide-line">{hist.data!.map((e, i) => (
            <li key={i} className="flex items-center gap-3 px-4 py-2.5 text-sm">{e.type === "quiz_attempt" ? <ClipboardCheck className="size-4 text-info" aria-hidden /> : e.type === "certificate" ? <Award className="size-4 text-gold" aria-hidden /> : <BookCheck className="size-4 text-up" aria-hidden />}
              <span className="flex-1"><Link href={e.type === "certificate" ? `/academy/courses/${e.slug}` : `/academy/lessons/${e.slug}`} className="hover:underline">{e.title}</Link><span className="block text-[11px] text-muted">{e.type === "quiz_attempt" ? `Quiz attempt: ${Math.round(e.score_percent ?? 0)}%` : e.type === "certificate" ? `Certificate ${e.code}` : "Lesson completed"}</span></span><span className="text-[11px] text-muted">{dateStr(e.at)}</span></li>))}</ul>}
        </Card>
      </div>
    </>
  );
}
