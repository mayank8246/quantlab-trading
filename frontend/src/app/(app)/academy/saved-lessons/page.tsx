"use client";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { CheckCircle2 } from "lucide-react";
import { get } from "@/lib/api";
import type { SavedRow } from "@/lib/academy";
import { PageHeader } from "@/components/shell";
import { Button, Card, EmptyState, ErrorState, PageSkeleton } from "@/components/ui/primitives";
import { dateStr } from "@/lib/utils";

export default function Page() {
  const q = useQuery({ queryKey: ["academy", "saved"], queryFn: () => get<SavedRow[]>("/academy/saved") });
  if (q.isLoading) return <PageSkeleton />;
  if (q.isError) return <ErrorState error={q.error} retry={() => q.refetch()} />;
  return (
    <>
      <PageHeader title="Saved lessons" sub="Bookmark a lesson from its page to find it here." />
      {q.data!.length === 0 ? <EmptyState title="Nothing saved yet" text="Use the Save button on any lesson." action={<Link href="/academy/courses"><Button>Browse courses</Button></Link>} /> :
        <Card><ul className="divide-y divide-line">{q.data!.map((s) => (
          <li key={s.slug}><Link href={`/academy/lessons/${s.slug}`} className="flex items-center gap-3 px-4 py-3 text-sm hover:bg-panel2/50"><span className="flex-1"><span className="font-medium">{s.title}</span><span className="block text-xs text-muted">{s.course_title} · saved {dateStr(s.saved_at)}</span></span>{s.completed && <CheckCircle2 className="size-4 text-up" aria-label="completed" />}</Link></li>))}</ul></Card>}
    </>
  );
}
