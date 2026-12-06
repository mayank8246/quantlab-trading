"use client";
import { useQuery } from "@tanstack/react-query";
import { get } from "@/lib/api";
import type { CourseCard } from "@/lib/academy";
import { PageHeader } from "@/components/shell";
import { ErrorState, Skeleton } from "@/components/ui/primitives";
import { CourseCardView } from "./bits";

export function CategoryPage({ title, sub, categories, children, toolsFirst }: { title: string; sub: string; categories: string[]; children?: React.ReactNode; toolsFirst?: boolean }) {
  const q = useQuery({ queryKey: ["academy", "courses", categories.join(",")], queryFn: async () => (await Promise.all(categories.map((c) => get<CourseCard[]>(`/academy/courses?category=${c}`)))).flat() });
  const courses = q.isLoading ? <Skeleton className="h-32" /> : q.isError ? <ErrorState error={q.error} retry={() => q.refetch()} /> : <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">{q.data!.map((c) => <CourseCardView key={c.id} c={c} />)}</div>;
  return (
    <>
      <PageHeader title={title} sub={sub} />
      {toolsFirst && <div className="mb-6 space-y-5">{children}</div>}
      <h2 className="mb-2 text-sm font-semibold">Courses</h2>
      <div className="mb-6">{courses}</div>
      {!toolsFirst && <div className="space-y-5">{children}</div>}
    </>
  );
}
