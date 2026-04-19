export function LogoMark({ className = "h-7 w-7" }: { className?: string }) {
  return (
    <svg
      className={className}
      viewBox="0 0 64 64"
      fill="none"
      role="img"
      aria-labelledby="verdia-logo-title verdia-logo-desc"
    >
      <title id="verdia-logo-title">Verdia mark</title>
      <desc id="verdia-logo-desc">
        A geometric V monogram.
      </desc>
      <rect x="8" y="8" width="48" height="48" rx="12" className="fill-accent/10 stroke-accent" />
      <path
        d="M16 20h8l8 16 8-16h8L36 44h-8L16 20Z"
        className="fill-none stroke-accent"
        strokeWidth="3.5"
        strokeLinejoin="miter"
      />
    </svg>
  );
}
