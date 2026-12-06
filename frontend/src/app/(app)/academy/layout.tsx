import { SubNav } from "@/components/academy/bits";

export default function AcademyLayout({ children }: { children: React.ReactNode }) {
  return (
    <>
      <SubNav />
      {children}
      <p className="mt-8 border-t border-line pt-3 text-[11px] text-muted">QUANTLAB Academy is educational. Nothing here is investment advice or a recommendation. Examples use fictional or clearly labelled historical data; simulations never involve real money or a broker.</p>
    </>
  );
}
