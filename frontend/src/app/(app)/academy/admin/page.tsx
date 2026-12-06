"use client";
import { useState } from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Eye, EyeOff, Plus, Trash2 } from "lucide-react";
import { api, del, errMsg, get, patch, post, put } from "@/lib/api";
import { CATEGORY_LABEL, LEVEL_LABEL, type LessonContent } from "@/lib/academy";
import { useMe } from "@/lib/hooks";
import { PageHeader } from "@/components/shell";
import { Button, Card, CardHeader, EmptyState, ErrorState, Field, Input, Notice, PageSkeleton, Select, Textarea } from "@/components/ui/primitives";
import { ConfirmDialog, useToast } from "@/components/ui/overlay";

type AdminCourse = { id: number; slug: string; title: string; category: string; level: string; is_published: boolean; summary: string; modules: { id: number; title: string; lessons: { id: number; slug: string; title: string; is_published: boolean; has_quiz: boolean }[] }[] };
type AdminLesson = { id: number; slug: string; title: string; visual: string | null; est_minutes: number; is_published: boolean; content: LessonContent; quiz: { title: string; pass_percent: number; questions: { text: string; options: string[]; correct_index: number; explanation: string }[] } | null; resources: { id: number; kind: string; title: string; url: string | null; has_image: boolean }[] };
const EMPTY: LessonContent = { what: "", why: "", how: "", simple: "", simple_hi: "", technical: "", example: "", mistakes: [], risks: [], exercise: "", extra: [], disclaimer: "" };
const lines = (s: string) => s.split("\n").map((x) => x.trim()).filter(Boolean);

function LessonEditor({ id, onClose }: { id: number; onClose: () => void }) {
  const toast = useToast(), qc = useQueryClient();
  const q = useQuery({ queryKey: ["academy", "admin", "lesson", id], queryFn: () => get<AdminLesson>(`/academy/admin/lessons/${id}`) });
  const [form, setForm] = useState<{ title: string; visual: string; est: number; c: LessonContent } | null>(null);
  const [quizText, setQuizText] = useState<string | null>(null);
  const [res, setRes] = useState({ kind: "link", title: "", url: "" });
  const inv = () => { qc.invalidateQueries({ queryKey: ["academy"] }); };
  const save = useMutation({ mutationFn: () => patch(`/academy/admin/lessons/${id}`, { title: f.title, visual: f.visual || null, est_minutes: f.est, content: f.c }), onSuccess: () => { toast("success", "Lesson saved"); inv(); }, onError: (e) => toast("error", errMsg(e)) });
  const pub = useMutation({ mutationFn: (p: boolean) => patch(`/academy/admin/lessons/${id}`, { is_published: p }), onSuccess: (_, p) => { toast("success", p ? "Published" : "Unpublished"); inv(); }, onError: (e) => toast("error", errMsg(e)) });
  const saveQuiz = useMutation({
    mutationFn: () => {
      // one question per block, separated by a blank line: question / options (one per line, prefix * on the correct one) / "why: explanation"
      const qs = (quizText ?? "").split(/\n\s*\n/).map((b) => lines(b)).filter((b) => b.length).map((b) => {
        const why = b.find((l) => l.toLowerCase().startsWith("why:")), opts = b.slice(1).filter((l) => l !== why);
        return { text: b[0], options: opts.map((o) => o.replace(/^\*\s*/, "")), correct_index: Math.max(0, opts.findIndex((o) => o.startsWith("*"))), explanation: why ? why.slice(4).trim() : "" };
      });
      return put(`/academy/admin/lessons/${id}/quiz`, { questions: qs });
    },
    onSuccess: () => { toast("success", "Quiz saved"); inv(); q.refetch(); }, onError: (e) => toast("error", errMsg(e)),
  });
  const addRes = useMutation({ mutationFn: () => post(`/academy/admin/lessons/${id}/resources`, res), onSuccess: () => { toast("success", "Resource added"); setRes({ kind: "link", title: "", url: "" }); q.refetch(); }, onError: (e) => toast("error", errMsg(e)) });
  const delRes = useMutation({ mutationFn: (rid: number) => del(`/academy/admin/resources/${rid}`), onSuccess: () => q.refetch(), onError: (e) => toast("error", errMsg(e)) });
  const upload = useMutation({ mutationFn: (file: File) => { const fd = new FormData(); fd.append("file", file); fd.append("title", file.name); return api(`/academy/admin/lessons/${id}/images`, { method: "POST", body: fd }); }, onSuccess: () => { toast("success", "Image uploaded"); q.refetch(); }, onError: (e) => toast("error", errMsg(e)) });

  if (q.isLoading) return <PageSkeleton />;
  if (q.isError) return <ErrorState error={q.error} retry={() => q.refetch()} />;
  const L = q.data!;
  const f = form ?? { title: L.title, visual: L.visual ?? "", est: L.est_minutes, c: { ...EMPTY, ...L.content } };
  const set = (p: Partial<LessonContent>) => setForm({ ...f, c: { ...f.c, ...p } });
  const quizDefault = (L.quiz?.questions ?? []).map((x) => [x.text, ...x.options.map((o, i) => (i === x.correct_index ? `* ${o}` : o)), x.explanation ? `why: ${x.explanation}` : ""].filter(Boolean).join("\n")).join("\n\n");
  const T = (label: string, key: "what" | "why" | "how" | "simple" | "simple_hi" | "technical" | "example" | "exercise", rows = 3) => <Field label={label}><Textarea rows={rows} value={f.c[key] ?? ""} onChange={(e) => set({ [key]: e.target.value })} /></Field>;
  return (
    <Card>
      <CardHeader title={`Edit lesson: ${L.slug}`} sub={L.is_published ? "Published" : "Draft (hidden from learners)"} right={<div className="flex gap-2"><Button size="sm" variant="outline" onClick={() => pub.mutate(!L.is_published)}>{L.is_published ? <EyeOff className="size-4" aria-hidden /> : <Eye className="size-4" aria-hidden />}{L.is_published ? "Unpublish" : "Publish"}</Button><Button size="sm" variant="ghost" onClick={onClose}>Close</Button></div>} />
      <div className="space-y-3 p-4">
        <div className="grid gap-3 sm:grid-cols-3"><Field label="Title"><Input value={f.title} onChange={(e) => setForm({ ...f, title: e.target.value })} /></Field><Field label="Visual key" hint="e.g. candles, rsi, compound. Blank = none"><Input value={f.visual} onChange={(e) => setForm({ ...f, visual: e.target.value })} /></Field><Field label="Minutes"><Input type="number" min={1} value={f.est} onChange={(e) => setForm({ ...f, est: Number(e.target.value) })} /></Field></div>
        {T("1. What is it?", "what")}{T("2. Why does it matter?", "why")}{T("3. How does it work?", "how", 5)}{T("4. In simple words", "simple")}{T("4b. Simple words (Hinglish)", "simple_hi")}{T("Technical view", "technical")}{T("5. Example (use fictional or properly dated, sourced facts)", "example")}
        <Field label="7. Common mistakes (one per line)"><Textarea rows={3} value={f.c.mistakes.join("\n")} onChange={(e) => set({ mistakes: lines(e.target.value) })} /></Field>
        <Field label="8. Risks (one per line)"><Textarea rows={3} value={f.c.risks.join("\n")} onChange={(e) => set({ risks: lines(e.target.value) })} /></Field>
        {T("10. Exercise", "exercise")}
        <Button onClick={() => save.mutate()} loading={save.isPending}>Save lesson</Button>

        <h3 className="border-t border-line pt-3 text-sm font-semibold">9. Quiz</h3>
        <Field label="Questions" hint="One block per question, blank line between blocks: first line = question; next lines = options; put * before the correct option; optional 'why: explanation' line."><Textarea rows={8} value={quizText ?? quizDefault} onChange={(e) => setQuizText(e.target.value)} /></Field>
        <Button variant="outline" onClick={() => saveQuiz.mutate()} loading={saveQuiz.isPending}>Save quiz</Button>

        <h3 className="border-t border-line pt-3 text-sm font-semibold">Resources</h3>
        <Notice tone="muted">Only add resources that really exist. Links and videos are stored as external URLs; QUANTLAB does not host or verify them. Images: PNG, JPEG, GIF or WebP, up to 1 MB (no SVG).</Notice>
        <ul className="space-y-1 text-sm">{L.resources.map((r) => <li key={r.id} className="flex items-center justify-between gap-2"><span>{r.title} <span className="text-xs text-muted">({r.kind}{r.url ? `: ${r.url}` : ""})</span></span><Button size="sm" variant="ghost" aria-label={`Remove ${r.title}`} onClick={() => delRes.mutate(r.id)}><Trash2 className="size-4" aria-hidden /></Button></li>)}{L.resources.length === 0 && <li className="text-xs text-muted">None yet.</li>}</ul>
        <div className="grid gap-2 sm:grid-cols-4"><Select aria-label="Resource kind" value={res.kind} onChange={(e) => setRes({ ...res, kind: e.target.value })}><option value="link">Link</option><option value="reference">Reference</option><option value="video">Video (external URL)</option></Select><Input aria-label="Resource title" placeholder="Title" value={res.title} onChange={(e) => setRes({ ...res, title: e.target.value })} /><Input aria-label="Resource URL" placeholder="https://…" value={res.url} onChange={(e) => setRes({ ...res, url: e.target.value })} /><Button variant="outline" onClick={() => addRes.mutate()} loading={addRes.isPending}>Add</Button></div>
        <Field label="Upload educational image"><Input type="file" accept="image/png,image/jpeg,image/gif,image/webp" onChange={(e) => { const file = e.target.files?.[0]; if (file) upload.mutate(file); e.target.value = ""; }} /></Field>
      </div>
    </Card>
  );
}

export default function Page() {
  const me = useMe(), toast = useToast(), qc = useQueryClient();
  const q = useQuery({ queryKey: ["academy", "admin", "courses"], queryFn: () => get<AdminCourse[]>("/academy/admin/courses"), enabled: !!me.data?.is_admin });
  const [edit, setEdit] = useState<number | null>(null);
  const [nc, setNc] = useState({ slug: "", title: "", summary: "", category: "investing", level: "beginner" });
  const [toDelete, setToDelete] = useState<AdminCourse | null>(null);
  const inv = () => qc.invalidateQueries({ queryKey: ["academy"] });
  const createCourse = useMutation({ mutationFn: () => post("/academy/admin/courses", { ...nc, is_published: false }), onSuccess: () => { toast("success", "Course created as a draft"); setNc({ ...nc, slug: "", title: "", summary: "" }); inv(); }, onError: (e) => toast("error", errMsg(e)) });
  const togglePub = useMutation({ mutationFn: (c: AdminCourse) => patch(`/academy/admin/courses/${c.id}`, { is_published: !c.is_published }), onSuccess: inv, onError: (e) => toast("error", errMsg(e)) });
  const addModule = useMutation({ mutationFn: ({ cid, title }: { cid: number; title: string }) => post(`/academy/admin/courses/${cid}/modules`, { title }), onSuccess: inv, onError: (e) => toast("error", errMsg(e)) });
  const addLesson = useMutation({ mutationFn: ({ mid, title }: { mid: number; title: string }) => post<{ id: number }>(`/academy/admin/modules/${mid}/lessons`, { slug: title.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 70) + "-" + Date.now().toString(36).slice(-4), title, is_published: false, content: { what: "", why: "", how: "", simple: "", example: "", exercise: "" } }), onSuccess: (r) => { inv(); setEdit(r.id); }, onError: (e) => toast("error", errMsg(e)) });
  const delCourse = useMutation({ mutationFn: (id: number) => del(`/academy/admin/courses/${id}`), onSuccess: () => { toast("success", "Course deleted"); setToDelete(null); inv(); }, onError: (e) => toast("error", errMsg(e)) });

  if (me.isLoading) return <PageSkeleton />;
  if (!me.data?.is_admin) return <EmptyState title="Administrators only" text="Your account is not listed in QL_ADMIN_EMAILS on the server, so you can learn here but not edit content." action={<Link href="/academy"><Button>Back to Academy</Button></Link>} />;
  if (q.isLoading) return <PageSkeleton />;
  if (q.isError) return <ErrorState error={q.error} retry={() => q.refetch()} />;
  const ask = (msg: string) => window.prompt(msg)?.trim();
  return (
    <>
      <PageHeader title="Academy content management" sub="Create courses, edit lessons and quizzes, attach real resources, and publish or unpublish. Drafts are hidden from learners." />
      <div className="grid gap-5 lg:grid-cols-2">
        <div className="space-y-4">
          <Card><CardHeader title="New course" /><form className="space-y-2 p-4" onSubmit={(e) => { e.preventDefault(); createCourse.mutate(); }}>
            <div className="grid gap-2 sm:grid-cols-2"><Field label="Title"><Input required value={nc.title} onChange={(e) => setNc({ ...nc, title: e.target.value })} /></Field><Field label="Slug" hint="lowercase-with-hyphens"><Input required pattern="[a-z0-9]+(-[a-z0-9]+)*" value={nc.slug} onChange={(e) => setNc({ ...nc, slug: e.target.value })} /></Field>
              <Field label="Category"><Select value={nc.category} onChange={(e) => setNc({ ...nc, category: e.target.value })}>{Object.entries(CATEGORY_LABEL).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</Select></Field><Field label="Level"><Select value={nc.level} onChange={(e) => setNc({ ...nc, level: e.target.value })}>{Object.entries(LEVEL_LABEL).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</Select></Field></div>
            <Field label="Summary"><Textarea rows={2} value={nc.summary} onChange={(e) => setNc({ ...nc, summary: e.target.value })} /></Field><Button type="submit" loading={createCourse.isPending}><Plus className="size-4" aria-hidden />Create draft</Button></form></Card>
          {q.data!.map((c) => (
            <Card key={c.id}><CardHeader title={c.title} sub={`${c.slug} · ${CATEGORY_LABEL[c.category]} · ${c.is_published ? "published" : "draft"}`} right={<div className="flex gap-1"><Button size="sm" variant="outline" onClick={() => togglePub.mutate(c)}>{c.is_published ? "Unpublish" : "Publish"}</Button><Button size="sm" variant="ghost" aria-label={`Delete ${c.title}`} onClick={() => setToDelete(c)}><Trash2 className="size-4" aria-hidden /></Button></div>} />
              <div className="space-y-3 p-4">{c.modules.map((m) => (
                <div key={m.id}><div className="flex items-center justify-between"><p className="text-xs font-medium text-muted">{m.title}</p><Button size="sm" variant="ghost" onClick={() => { const t = ask("Lesson title"); if (t) addLesson.mutate({ mid: m.id, title: t }); }}><Plus className="size-3" aria-hidden />Lesson</Button></div>
                  <ul>{m.lessons.map((l) => <li key={l.id}><button onClick={() => setEdit(l.id)} className="flex w-full items-center justify-between rounded px-2 py-1 text-left text-sm hover:bg-panel2/60"><span>{l.title}</span><span className="text-[11px] text-muted">{l.is_published ? "" : "draft · "}{l.has_quiz ? "quiz" : "no quiz"}</span></button></li>)}</ul></div>))}
                <Button size="sm" variant="outline" onClick={() => { const t = ask("Module title"); if (t) addModule.mutate({ cid: c.id, title: t }); }}><Plus className="size-3" aria-hidden />Module</Button></div></Card>
          ))}
        </div>
        <div>{edit ? <LessonEditor key={edit} id={edit} onClose={() => setEdit(null)} /> : <EmptyState title="Select a lesson" text="Pick a lesson on the left to edit its content, quiz and resources." />}</div>
      </div>
      <ConfirmDialog open={!!toDelete} title="Delete course?" text={`This permanently deletes "${toDelete?.title}", all its lessons, quizzes and learner progress. It cannot be undone.`} confirmLabel="Delete" danger onConfirm={() => toDelete && delCourse.mutate(toDelete.id)} onCancel={() => setToDelete(null)} />
    </>
  );
}
