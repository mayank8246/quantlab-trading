"use client";
import { CategoryPage } from "@/components/academy/category";
import { GreeksTool, PayoffTool } from "@/components/academy/tools";
import { Notice } from "@/components/ui/primitives";

export default function Page() {
  return (
    <CategoryPage title="Futures & options (education only)" sub="Understand how derivatives work and why they are risky. No live prices, no broker, no orders and no personal recommendations." categories={["derivatives"]}>
      <Notice>Derivatives can lose more than the amount first put in (especially short options and leveraged futures). Many retail participants lose money. This section teaches mechanics only.</Notice>
      <PayoffTool /><GreeksTool />
    </CategoryPage>
  );
}
