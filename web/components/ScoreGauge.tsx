"use client";

import { bandColor } from "@/lib/utils";

export function ScoreGauge({ score, band }: { score: number; band: string }) {
  const clamped = Math.max(0, Math.min(100, score));
  const angle = (clamped / 100) * 180;

  return (
    <div className="panel p-6 flex flex-col items-center">
      <div className="text-xs uppercase tracking-wider text-slate-400">Rolling metabolic score (7d)</div>
      <svg viewBox="0 0 200 120" className="w-full max-w-sm mt-3">
        <defs>
          <linearGradient id="grad" x1="0" y1="0" x2="1" y2="0">
            <stop offset="0%" stopColor="#16a34a" />
            <stop offset="50%" stopColor="#f59e0b" />
            <stop offset="100%" stopColor="#dc2626" />
          </linearGradient>
        </defs>
        <path
          d="M 20 100 A 80 80 0 0 1 180 100"
          fill="none"
          stroke="url(#grad)"
          strokeWidth="16"
          strokeLinecap="round"
        />
        <g transform={`rotate(${angle - 90} 100 100)`}>
          <line x1="100" y1="100" x2="100" y2="30" stroke="#e2e8f0" strokeWidth="4" strokeLinecap="round" />
          <circle cx="100" cy="100" r="6" fill="#e2e8f0" />
        </g>
      </svg>
      <div className="mt-2 text-4xl font-bold tabular-nums">{clamped.toFixed(1)}</div>
      <div className={`mt-1 font-semibold uppercase text-sm tracking-wide ${bandColor(band)}`}>
        {band}
      </div>
    </div>
  );
}
