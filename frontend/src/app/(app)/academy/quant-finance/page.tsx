"use client";
import Link from "next/link";
import { CategoryPage } from "@/components/academy/category";
import { StrategyComparison } from "@/components/academy/tools";
import { Card } from "@/components/ui/primitives";

export default function Page() {
  return (
    <CategoryPage title="Quant finance" sub="Statistics, risk and testing methods behind systematic strategies, with a sandbox to see why one backtest proves little." categories={["quant_finance"]}>
      <StrategyComparison />
      <Card className="p-4 text-sm">Ready to test your own idea on the platform&apos;s data? Use <Link href="/backtesting" className="text-info hover:underline">Backtesting</Link> and <Link href="/risk-analysis" className="text-info hover:underline">Risk Analysis</Link>. Those results are simulations too.</Card>
    </CategoryPage>
  );
}
