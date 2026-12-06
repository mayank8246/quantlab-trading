"use client";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { GraduationCap, Search, BarChart3, BookOpenText, Briefcase, FlaskConical, Gauge, LayoutDashboard, LineChart, LogOut, Menu, Settings, ShieldAlert, X, ChevronRight } from "lucide-react";
import { Logo } from "./logo";
import { cn } from "@/lib/utils";
import { post } from "@/lib/api";
import { useInstruments, useMe } from "@/lib/hooks";
import { PageSkeleton, ErrorState } from "./ui/primitives";

export const NAV = [
  { href: "/dashboard", label: "Overview", icon: LayoutDashboard },
  { href: "/market-data", label: "Market Data", icon: LineChart },
  { href: "/analytics", label: "Analytics", icon: BarChart3 },
  { href: "/strategy-lab", label: "Strategy Lab", icon: FlaskConical },
  { href: "/backtesting", label: "Backtesting", icon: Gauge },
  { href: "/risk-analysis", label: "Risk Analysis", icon: ShieldAlert },
  { href: "/portfolio", label: "Portfolio", icon: Briefcase },
  { href: "/reports", label: "Research Reports", icon: BookOpenText },
  { href: "/academy", label: "Learn & Explore", icon: GraduationCap },
  { href: "/settings", label: "Settings", icon: Settings },
];

function NavList({ onNavigate }: { onNavigate?: () => void }) {
  const path = usePathname();
  return (
    <nav aria-label="Main" className="space-y-0.5 px-3">
      {NAV.map(({ href, label, icon: Icon }) => {
        const active = path === href || path.startsWith(href + "/");
        return (
          <Link key={href} href={href} onClick={onNavigate} aria-current={active ? "page" : undefined}
            className={cn("flex items-center gap-2.5 rounded-md px-3 py-2 text-sm transition-colors", active ? "bg-gold/10 text-gold shadow-[inset_3px_0_0_var(--gold)]" : "text-muted hover:bg-panel2/60 hover:text-fg")}>
            <Icon className="size-4" aria-hidden />{label}
          </Link>
        );
      })}
    </nav>
  );
}

function Breadcrumbs() {
  const path = usePathname();
  const cur = NAV.find((n) => path === n.href || path.startsWith(n.href + "/"));
  const rest = path.split("/").filter(Boolean).slice(1);
  return (
    <ol className="flex items-center gap-1.5 text-sm" aria-label="Breadcrumb">
      <li className="text-muted">QUANTLAB</li>
      <ChevronRight className="size-3.5 text-muted" aria-hidden />
      <li className={rest.length ? "text-muted" : "font-medium"}>{cur?.label ?? "Page"}</li>
      {rest.map((r) => (<li key={r} className="flex items-center gap-1.5 font-medium"><ChevronRight className="size-3.5 text-muted" aria-hidden />{r}</li>))}
    </ol>
  );
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const [open, setOpen] = useState(false);
  const router = useRouter();
  const qc = useQueryClient();
  const me = useMe();
  const inst = useInstruments();
  const demo = !!inst.data?.some((i) => i.data_source?.freshness === "demo");
  const today = new Date().toLocaleDateString("en-IN", { dateStyle: "medium" });
  if (me.isError && (me.error as { status?: number }).status === 401 && typeof window !== "undefined") window.location.replace(`/login?next=${encodeURIComponent(window.location.pathname)}`);

  async function logout() {
    try { await post("/auth/logout"); } finally { qc.clear(); router.replace("/login"); router.refresh(); }
  }

  return (
    <div className="min-h-screen">
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-60 flex-col border-r border-line bg-panel lg:flex">
        <div className="px-5 py-5"><Logo /></div>
        <div className="flex-1 overflow-y-auto"><NavList /></div>
        <div className="m-3 rounded-xl border border-line bg-gradient-to-br from-gold/15 via-panel2 to-panel p-4">
          <p className="text-sm font-semibold leading-snug">Build. Analyze. Backtest.</p>
          <p className="mt-1 text-xs text-muted">Test ideas on history, honestly.</p>
        </div>
        <p className="px-5 pb-3 text-[10px] leading-snug text-muted">Educational & simulated. Not investment advice. No real trading.<span className="mt-1 block">v1.0.0</span></p>
      </aside>

      {open && (
        <div className="fixed inset-0 z-40 lg:hidden" role="dialog" aria-modal="true" aria-label="Navigation">
          <div className="absolute inset-0 bg-black/60" onClick={() => setOpen(false)} />
          <div className="absolute inset-y-0 left-0 flex w-64 flex-col bg-panel py-4">
            <div className="flex items-center justify-between px-5 pb-4"><Logo /><button aria-label="Close menu" onClick={() => setOpen(false)}><X className="size-5" /></button></div>
            <NavList onNavigate={() => setOpen(false)} />
          </div>
        </div>
      )}

      <div className="lg:pl-60">
        <header className="sticky top-0 z-20 flex h-16 items-center gap-3 border-b border-line bg-bg/90 px-4 backdrop-blur sm:px-6">
          <button className="lg:hidden" aria-label="Open menu" onClick={() => setOpen(true)}><Menu className="size-5" /></button>
          <form role="search" onSubmit={(e) => { e.preventDefault(); const q = new FormData(e.currentTarget).get("q"); router.push(`/market-data?q=${encodeURIComponent(String(q ?? ""))}`); }} className="relative hidden max-w-md flex-1 sm:block">
            <Search className="absolute left-3 top-1/2 size-4 -translate-y-1/2 text-muted" aria-hidden />
            <input name="q" aria-label="Search instruments" placeholder="Search stocks (e.g. RELIANCE, TCS...)" className="w-full rounded-xl border border-line bg-panel py-2.5 pl-9 pr-3 text-sm placeholder:text-muted/70 focus:border-gold focus:outline-none" />
          </form>
          <div className="min-w-0 flex-1 truncate sm:hidden"><Breadcrumbs /></div>
          <div className="ml-auto flex items-center gap-4">
            <span className={cn("hidden items-center gap-2 text-xs md:flex", demo ? "text-amber" : "text-gold")} title={demo ? "Prices are simulated, not market quotes" : "Data source is user-supplied"}>
              <i className={cn("size-2 rounded-full", demo ? "bg-amber" : "bg-gold")} />{demo ? "Demo data" : "Historical data"}
            </span>
            <span className="num hidden text-xs text-muted lg:inline">{today}</span>
            <button onClick={logout} className="hidden items-center gap-1.5 rounded-md px-2 py-1.5 text-xs text-muted hover:bg-panel2 hover:text-fg sm:inline-flex"><LogOut className="size-3.5" aria-hidden />Sign out</button>
            <span title={me.data?.email} className="grid size-9 place-items-center rounded-full bg-gold text-sm font-bold text-[#04140c]" aria-label={`Signed in as ${me.data?.display_name ?? ""}`}>{(me.data?.display_name ?? "?").charAt(0).toUpperCase()}</span>
          </div>
        </header>
        <main className="mx-auto max-w-[1400px] p-4 sm:p-6">
          <div className="mb-3 hidden sm:block"><Breadcrumbs /></div>
          {me.isLoading ? <PageSkeleton /> : me.isError ? <ErrorState error={me.error} retry={() => me.refetch()} /> : children}
        </main>
      </div>
    </div>
  );
}

export function PageHeader({ title, sub, right }: { title: string; sub?: string; right?: React.ReactNode }) {
  return (
    <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
      <div><h1 className="text-xl font-semibold">{title}</h1>{sub && <p className="mt-1 max-w-3xl text-sm text-muted">{sub}</p>}</div>
      {right}
    </div>
  );
}
