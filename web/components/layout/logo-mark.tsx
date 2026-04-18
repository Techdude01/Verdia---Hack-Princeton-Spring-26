export function LogoMark({ className = "h-7 w-7" }: { className?: string }) {
  return (
    <svg
      className={className}
      viewBox="0 0 64 64"
      fill="none"
      role="img"
      aria-labelledby="mcb-logo-title mcb-logo-desc"
    >
      <title id="mcb-logo-title">Metabolic Circuit Breaker mark</title>
      <desc id="mcb-logo-desc">
        A geometric MCB monogram built from sharp modular paths.
      </desc>
      <rect x="8" y="8" width="48" height="48" rx="12" className="fill-accent/10 stroke-accent" />
      <path
        d="M16 44V20h8l8 11 8-11h8v24h-8V32l-8 10-8-10v12h-8Z"
        className="fill-none stroke-accent"
        strokeWidth="3.5"
        strokeLinejoin="miter"
      />
      <path d="M46 20v24" className="stroke-accent" strokeWidth="3.5" />
      <path d="M46 32h8" className="stroke-accent" strokeWidth="3.5" />
    </svg>
  );
}
