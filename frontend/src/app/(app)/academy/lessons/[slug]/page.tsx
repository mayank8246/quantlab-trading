"use client";
import { use, useState } from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bookmark, BookmarkCheck, CheckCircle2, ChevronLeft, ChevronRight, ExternalLink } from "lucide-react";
import { errMsg, get, post, put } from "@/lib/api";
import type { Lesson, QuizResult } from "@/lib/academy";
import { CATEGORY_LABEL } from "@/lib/academy";
import { PageHeader } from "@/components/shell";
import { Button, Card, CardHeader, ErrorState, Notice, PageSkeleton } from "@/components/ui/primitives";
import { useToast } from "@/components/ui/overlay";
import { LessonVisual } from "@/components/academy/visuals";
import { LevelBadge } from "@/components/academy/bits";
import { cn } from "@/lib/utils";

type Depth = "simple" | "detailed" | "technical";

function Section({ n, title, children }: { n: number; title: string; children: React.ReactNode }) {
  return (
    <section aria-labelledby={`s${n}`} className="rounded-xl border border-line bg-panel p-4">
      <h2 id={`s${n}`} className="mb-2 text-sm font-semibold"><span className="mr-2 text-gold">{n}.</span>{title}</h2>
      {children}
    </section>
  );
}
const Text = ({ children }: { children: React.ReactNode }) => <p className="whitespace-pre-line text-sm leading-relaxed text-fg/90">{children}</p>;
const List = ({ items }: { items: string[] }) => <ul className="list-disc space-y-1 pl-5 text-sm leading-relaxed text-fg/90">{items.map((i, k) => <li key={k}>{i}</li>)}</ul>;

function Quiz({ lesson, onDone }: { lesson: Lesson; onDone: () => void }) {
  const toast = useToast();
  const q = lesson.quiz!;
  const [ans, setAns] = useState<(number | null)[]>(() => q.questions.map(() => null));
  const [res, setRes] = useState<QuizResult | null>(null);
  const submit = useMutation({
    mutationFn: () => post<QuizResult>(`/academy/lessons/${lesson.slug}/quiz`, { answers: ans }),
    onSuccess: (r) => { setRes(r); onDone(); if (r.certificate_code) toast("success", "Course complete: certificate issued"); },
    onError: (e) => toast("error", errMsg(e)),
  });
  return (
    <div className="space-y-4">
      {q.questions.map((qq, qi) => {
        const r = res?.results[qi];
        return (
          <fieldset key={qq.id} className="space-y-1.5">
            <legend className="mb-1 text-sm font-medium">{qi + 1}. {qq.text}</legend>
            {qq.options.map((o, oi) => {
              const chosen = ans[qi] === oi, right = r && r.correct_index === oi, wrong = r && chosen && !r.correct;
              return (
                <label key={oi} className={cn("flex cursor-pointer items-start gap-2 rounded-md border px-3 py-2 text-sm", right ? "border-up bg-up/10" : wrong ? "border-down bg-down/10" : chosen ? "border-gold" : "border-line hover:bg-panel2/60", res && "cursor-default")}>
                  <input type="radio" className="mt-1" name={`q${qq.id}`} checked={chosen} disabled={!!res} onChange={() => setAns(ans.map((a, i) => (i === qi ? oi : a)))} />
                  <span>{o}{right && <span className="ml-2 text-xs text-up">correct</span>}</span>
                </label>
              );
            })}
            {r && <p className="rounded-md bg-panel2/60 px-3 py-2 text-xs text-muted">{r.explanation}</p>}
          </fieldset>
        );
      })}
      {res ? (
        <div role="status" className={cn("rounded-md border p-3 text-sm", res.passed ? "border-up" : "border-amber")}>
          Score: <b>{res.score_percent}%</b> ({res.correct}/{res.total}). {res.passed ? "Passed" : `Pass mark is ${res.pass_percent}%`}.
          <Button className="ml-3" size="sm" variant="outline" onClick={() => { setRes(null); setAns(q.questions.map(() => null)); }}>Try again</Button>
        </div>
      ) : <Button onClick={() => submit.mutate()} loading={submit.isPending}>Check answers</Button>}
      {q.best_score != null && <p className="text-xs text-muted">Your best score on this quiz: {Math.round(q.best_score)}%. Answers are graded on the server.</p>}
    </div>
  );
}

export default function Page({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = use(params);
  const toast = useToast();
  const qc = useQueryClient();
  const [depth, setDepth] = useState<Depth>("detailed");
  const [hi, setHi] = useState(false);
  const q = useQuery({ queryKey: ["academy", "lesson", slug], queryFn: () => get<Lesson>(`/academy/lessons/${slug}`) });
  const refresh = () => { qc.invalidateQueries({ queryKey: ["academy"] }); };
  const complete = useMutation({
    mutationFn: (completed: boolean) => put<{ certificate_code: string | null }>(`/academy/lessons/${slug}/complete`, { completed }),
    onSuccess: (r, c) => { toast("success", c ? (r.certificate_code ? "Lesson complete. Course certificate issued!" : "Lesson marked complete") : "Marked as not complete"); refresh(); },
    onError: (e) => toast("error", errMsg(e)),
  });
  const save = useMutation({ mutationFn: (s: boolean) => put(`/academy/lessons/${slug}/save`, { completed: s }), onSuccess: (_, s) => { toast("success", s ? "Saved" : "Removed from saved"); refresh(); }, onError: (e) => toast("error", errMsg(e)) });

  if (q.isLoading) return <PageSkeleton />;
  if (q.isError) return <ErrorState error={q.error} retry={() => q.refetch()} />;
  const l = q.data!, c = l.content;

  return (
    <>
      <PageHeader title={l.title} sub={`${l.course.title} · ${l.module_title} · ${l.est_minutes} min · ${CATEGORY_LABEL[l.course.category] ?? ""}`}
        right={<div className="flex items-center gap-2"><LevelBadge level={l.course.level} />
          <Button variant="outline" size="sm" onClick={() => save.mutate(!l.saved)} aria-pressed={l.saved}>{l.saved ? <BookmarkCheck className="size-4" aria-hidden /> : <Bookmark className="size-4" aria-hidden />}{l.saved ? "Saved" : "Save"}</Button></div>} />
      {!l.is_published && <Notice>This lesson is an unpublished draft (visible to admins only).</Notice>}
      <div className="mb-4 flex flex-wrap items-center gap-4 rounded-lg border border-line bg-panel px-3 py-2 text-xs">
        <div role="group" aria-label="Explanation depth" className="flex items-center gap-1"><span className="mr-1 text-muted">Depth</span>
          {(["simple", "detailed", "technical"] as Depth[]).map((d) => <button key={d} aria-pressed={depth === d} onClick={() => setDepth(d)} className={cn("rounded px-2 py-1 capitalize", depth === d ? "bg-gold/15 text-gold" : "text-muted hover:text-fg")}>{d}</button>)}</div>
        <div role="group" aria-label="Language of the plain-language explanation" className="flex items-center gap-1"><span className="mr-1 text-muted">Language</span>
          {[["English", false], ["Hinglish", true]].map(([lab, v]) => <button key={String(lab)} aria-pressed={hi === v} onClick={() => setHi(v as boolean)} className={cn("rounded px-2 py-1", hi === v ? "bg-gold/15 text-gold" : "text-muted hover:text-fg")}>{lab as string}</button>)}</div>
      </div>

      <div className="mx-auto max-w-3xl space-y-4">
        <Section n={1} title="What is it?"><Text>{c.what}</Text></Section>
        <Section n={2} title="Why does it matter?"><Text>{c.why}</Text></Section>
        {depth !== "simple" && <Section n={3} title="How does it work?"><Text>{c.how}</Text></Section>}
        <Section n={4} title={hi ? "Simple words (Hinglish)" : "In simple words"}><Text>{hi ? (c.simple_hi || "Hinglish version not written for this lesson yet. English shown:\n" + c.simple) : c.simple}</Text></Section>
        {depth === "technical" && c.technical && <Section n={4} title="Technical view"><Text>{c.technical}</Text></Section>}
        <Section n={5} title="Example"><Text>{c.example}</Text></Section>
        {l.visual && l.visual !== "none" && <Section n={6} title="Visual"><LessonVisual name={l.visual} /></Section>}
        <Section n={7} title="Common mistakes"><List items={c.mistakes} /></Section>
        <Section n={8} title="Risks and limits"><List items={c.risks} /></Section>
        {depth === "technical" && c.extra?.map((x) => <Card key={x.title} className="p-4"><h3 className="mb-1 text-sm font-semibold">{x.title}</h3><Text>{x.text}</Text></Card>)}
        {l.quiz && <Section n={9} title={`Quiz: ${l.quiz.title}`}><Quiz lesson={l} onDone={refresh} /></Section>}
        <Section n={10} title="Exercise"><Text>{c.exercise}</Text></Section>

        {l.resources.length > 0 && (
          <Card><CardHeader title="Resources" sub="Added by course admins. Links open external sites that QUANTLAB does not host or control." />
            <ul className="space-y-2 p-4 text-sm">{l.resources.map((r) => (
              <li key={r.id}>{r.kind === "image" ? <figure><img src={`/api/v1/academy/resources/${r.id}/file`} alt={r.title} className="max-h-72 rounded-md border border-line" /><figcaption className="mt-1 text-xs text-muted">{r.title}</figcaption></figure>
                : <a href={r.url ?? "#"} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1.5 text-info hover:underline"><ExternalLink className="size-3.5" aria-hidden />{r.title}<span className="text-xs text-muted">({r.kind}, external)</span></a>}</li>))}</ul></Card>
        )}

        <p className="text-[11px] text-muted">{c.disclaimer || l.disclaimer}</p>

        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-line pt-4">
          <div>{l.prev_slug ? <Link href={`/academy/lessons/${l.prev_slug}`}><Button variant="outline"><ChevronLeft className="size-4" aria-hidden />Previous</Button></Link> : <Link href={`/academy/courses/${l.course.slug}`}><Button variant="ghost">Course outline</Button></Link>}</div>
          <Button variant={l.completed ? "outline" : "primary"} loading={complete.isPending} onClick={() => complete.mutate(!l.completed)}><CheckCircle2 className="size-4" aria-hidden />{l.completed ? "Completed (undo)" : "Mark complete"}</Button>
          <div>{l.next_slug ? <Link href={`/academy/lessons/${l.next_slug}`}><Button variant="outline">Next<ChevronRight className="size-4" aria-hidden /></Button></Link> : <Link href={`/academy/courses/${l.course.slug}`}><Button variant="outline">Back to course</Button></Link>}</div>
        </div>
      </div>
    </>
  );
}
