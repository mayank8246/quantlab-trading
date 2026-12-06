"use client";
import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { get } from "@/lib/api";
import type { CourseCard } from "@/lib/academy";
import { CategoryPage } from "@/components/academy/category";
import { LevelBadge } from "@/components/academy/bits";
import { StrategyComparison } from "@/components/academy/tools";
import { Card, CardHeader, Notice } from "@/components/ui/primitives";

const FACTS: Record<string, [string, string, string]> = {
  "intraday-trading": ["Minutes to hours; closed same day", "Needs speed, discipline and costs control", "Costs and fast losses dominate; many fail"],
  "swing-trading": ["Days to weeks", "Chart reading, risk sizing", "Overnight gaps"],
  scalping: ["Seconds to minutes", "Very low costs, execution speed", "Fees and spreads can erase edge"],
  "positional-trading": ["Weeks to months", "Trend and fundamentals", "Large drawdowns while waiting"],
  "momentum-trading": ["Days to months", "Ranking by past returns", "Sharp reversals ('momentum crashes')"],
  "trend-following": ["Weeks to years", "Rules for entries, exits and sizing", "Long flat or losing stretches"],
  "mean-reversion": ["Hours to weeks", "Statistics, valuation of 'normal'", "Trends do not revert: losses can compound"],
  "algorithmic-trading": ["Any", "Programming, data, testing", "Bugs, overfitting, data errors"],
  "quantitative-trading": ["Any", "Statistics, portfolio theory", "Models fail when regimes change"],
  "paper-trading": ["Any", "None: it is practice", "Easy to be careless without real stakes"],
};

export default function Page() {
  const q = useQuery({ queryKey: ["academy", "courses", "trading_styles"], queryFn: () => get<CourseCard[]>("/academy/courses?category=trading_styles") });
  return (
    <CategoryPage title="Trading styles" sub="Ten ways people approach markets. Each lesson covers the meaning, how it works, time horizon, knowledge needed, example, advantages, limitations, risks, mistakes and an assessment." categories={["trading_styles"]} toolsFirst>
      <Notice>Statistically, most active retail traders lose money after costs. Nothing here suggests any style is a way to make money.</Notice>
      <Card><CardHeader title="At a glance" sub="Compare the ten styles. Open a course for the full 10-part lesson and quiz." />
        <div className="overflow-x-auto"><table className="w-full text-xs"><thead><tr className="text-left text-muted"><th className="px-4 py-2">Style</th><th>Typical horizon</th><th>What it demands</th><th>Main danger</th></tr></thead>
          <tbody>{(q.data ?? []).map((c) => { const f = FACTS[c.slug]; return <tr key={c.id} className="border-t border-line align-top"><td className="px-4 py-2"><Link href={`/academy/courses/${c.slug}`} className="font-medium hover:underline">{c.title}</Link> <LevelBadge level={c.level} /></td><td>{f?.[0]}</td><td>{f?.[1]}</td><td>{f?.[2]}</td></tr>; })}</tbody></table></div></Card>
      <StrategyComparison />
    </CategoryPage>
  );
}
