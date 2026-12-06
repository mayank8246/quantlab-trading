"use client";
import { use } from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Award, CheckCircle2, Circle, ExternalLink } from "lucide-react";
import { errMsg, get, post } from "@/lib/api";
import type { CourseDetail } from "@/lib/academy";
import { CATEGORY_LABEL } from "@/lib/academy";
import { PageHeader } from "@/components/shell";
import { Button, Card, CardHeader, ErrorState, Notice, PageSkeleton } from "@/components/ui/primitives";
import { useToast } from "@/components/ui/overlay";
import { LevelBadge, ProgressBar } from "@/components/academy/bits";

export default function Page({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = use(params);
  const toast = useToast();
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["academy", "course", slug], queryFn: () => get<CourseDetail>(`/academy/courses/${slug}`) });
  const enroll = useMutation({ mutationFn: () => post(`/academy/courses/${slug}/enroll`), onSuccess: () => { toast("success", "Enrolled"); qc.invalidateQueries({ queryKey: ["academy"] }); }, onError: (e) => toast("error", errMsg(e)) });
  if (q.isLoading) return <PageSkeleton />;
  if (q.isError) return <ErrorState error={q.error} retry={() => q.refetch()} />;
  const c = q.data!;
  const start = c.next_lesson_slug ?? c.modules[0]?.lessons[0]?.slug;
  return (
    <>
      <PageHeader title={c.title} sub={c.summary} right={<div className="flex items-center gap-2"><LevelBadge level={c.level} /><span className="text-xs text-muted">{CATEGORY_LABEL[c.category]}</span></div>} />
      {!c.is_published && <Notice>Draft course: visible to admins only.</Notice>}
      <div className="grid gap-5 lg:grid-cols-3">
        <div className="space-y-4 lg:col-span-2">
          {c.modules.map((m) => (
            <Card key={m.id}><CardHeader title={m.title} />
              <ul className="divide-y divide-line">{m.lessons.map((l) => (
                <li key={l.id}><Link href={`/academy/lessons/${l.slug}`} className="flex items-center gap-3 px-4 py-2.5 text-sm hover:bg-panel2/50">
                  {l.completed ? <CheckCircle2 className="size-4 text-up" aria-label="completed" /> : <Circle className="size-4 text-muted" aria-label="not completed" />}
                  <span className="flex-1">{l.title}{!l.is_published && <span className="ml-2 rounded bg-amber/15 px-1.5 py-0.5 text-[10px] text-amber">draft</span>}</span>
                  {l.best_quiz_score != null && <span className="num text-xs text-muted">quiz {Math.round(l.best_quiz_score)}%</span>}
                  <span className="text-xs text-muted">{l.est_minutes} min</span></Link></li>))}</ul></Card>
          ))}
        </div>
        <div className="space-y-4">
          <Card className="p-4">
            <p className="text-sm font-medium">{c.n_completed} of {c.n_lessons} lessons complete</p>
            <div className="mt-2"><ProgressBar value={c.progress_percent} label="Course progress" /></div>
            <div className="mt-3 flex gap-2">
              {start && <Link href={`/academy/lessons/${start}`}><Button>{c.n_completed ? "Resume" : "Start course"}</Button></Link>}
              {!c.enrolled && <Button variant="outline" loading={enroll.isPending} onClick={() => enroll.mutate()}>Enrol</Button>}
            </div>
            {c.certificate_code ? <Link href="/academy/progress" className="mt-3 flex items-center gap-1.5 text-sm text-up"><Award className="size-4" aria-hidden />Certificate {c.certificate_code}</Link>
              : <p className="mt-3 text-[11px] text-muted">Certificate: complete every lesson, attempt every quiz and average at least 70% on best attempts. Internal certificate, not an accredited credential.</p>}
          </Card>
          {c.references.length > 0 && (
            <Card><CardHeader title="References" sub="Real, checkable sources. Open them to verify and read further." />
              <ul className="space-y-2 p-4 text-sm">{c.references.map((r) => <li key={r.url}><a href={r.url} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1.5 text-info hover:underline"><ExternalLink className="size-3.5" aria-hidden />{r.title}</a>{r.note && <p className="text-xs text-muted">{r.note}</p>}</li>)}</ul></Card>
          )}
        </div>
      </div>
    </>
  );
}
