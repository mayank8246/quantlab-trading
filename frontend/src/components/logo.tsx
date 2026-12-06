export function LogoMark({ size = 30 }: { size?: number }) {
  // Rising bars with a trend arrow: minimal, geometric.
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" fill="none" aria-hidden>
      <rect x="4" y="19" width="5" height="9" rx="1" fill="#22c07a" opacity=".55" />
      <rect x="12" y="13" width="5" height="15" rx="1" fill="#22c07a" opacity=".8" />
      <rect x="20" y="7" width="5" height="21" rx="1" fill="#22c07a" />
      <path d="M4 12 13 6l5 4 9-7" stroke="#e6e9ef" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}
export function Logo({ compact = false }: { compact?: boolean }) {
  return (
    <div className="flex items-center gap-2.5">
      <LogoMark />
      {!compact && (
        <div className="leading-tight">
          <p className="text-base font-bold tracking-wide">QUANTLAB</p>
          <p className="text-[10px] text-muted">Quantitative Trading Research Platform</p>
        </div>
      )}
    </div>
  );
}
