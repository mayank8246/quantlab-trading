"use client";
import { CategoryPage } from "@/components/academy/category";
import { CandlestickExplorer, ChartExercise, IndicatorExplorer, TerminologyGuide } from "@/components/academy/tools";

export default function Page() {
  return (
    <CategoryPage title="Technical analysis" sub="Read charts without the hype: candlesticks, indicators and terminology, with formulas shown and every price series clearly fictional." categories={["technical_analysis"]}>
      <CandlestickExplorer /><IndicatorExplorer /><ChartExercise /><TerminologyGuide />
    </CategoryPage>
  );
}
