"use client";
import { CategoryPage } from "@/components/academy/category";
import { CompoundCalculator, DiversificationTool, ReturnsCalculator, RiskRewardCalculator, SipCalculator } from "@/components/academy/tools";

export default function Page() {
  return (
    <CategoryPage title="Investing" sub="Investing is owning assets for long-term growth and income; trading is trying to profit from shorter-term price moves. Both involve risk. These calculators show their formulas and assumptions." categories={["investing", "stock_market"]}>
      <CompoundCalculator /><SipCalculator /><ReturnsCalculator /><DiversificationTool /><RiskRewardCalculator />
    </CategoryPage>
  );
}
