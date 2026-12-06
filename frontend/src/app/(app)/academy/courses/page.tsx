"use client";
import { Suspense, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { get } from "@/lib/api";
import { CATEGORY_LABEL, LEVEL_LABEL, type CourseCard } from "@/lib/academy";
import { PageHeader } from "@/components/shell";
import { EmptyState, ErrorState, Input, PageSkeleton, Select } from "@/components/ui/primitives";
import { CourseCardView } from "@/components/academy/bits";

function Inner() {
  const [category, setCategory] = useState(""), [level, setLevel] = useState(""), [text, setText] = useState("");
  const qs = new URLSearchParams({ ...(category && { category }), ...(level && { level }), ...(text && { q: text }) }).toString();
  const q = useQuery({ queryKey: ["academy", "courses", qs], queryFn: () => get<CourseCard[]>(`/academy/courses?${qs}`) });
  return (
    <>
      <PageHeader title="Courses" sub="Pick a path. Every lesson follows the same ten-part format and ends with a quiz and an exercise." />
      <div className="mb-4 grid gap-2 sm:grid-cols-3">
        <Input aria-label="Search courses" placeholder="Search courses" value={text} onChange={(e) => setText(e.target.value)} />
        <Select aria-label="Category" value={category} onChange={(e) => setCategory(e.target.value)}><option value="">All categories</option>{Object.entries(CATEGORY_LABEL).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</Select>
        <Select aria-label="Level" value={level} onChange={(e) => setLevel(e.target.value)}><option value="">All levels</option>{Object.entries(LEVEL_LABEL).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</Select>
      </div>
      {q.isLoading ? <PageSkeleton /> : q.isError ? <ErrorState error={q.error} retry={() => q.refetch()} /> : q.data!.length === 0 ? <EmptyState title="No courses match" text="Try clearing a filter." /> :
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">{q.data!.map((c) => <CourseCardView key={c.id} c={c} />)}</div>}
    </>
  );
}
export default function Page() { return <Suspense fallback={<PageSkeleton />}><Inner /></Suspense>; }
