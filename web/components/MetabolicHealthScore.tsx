"use client";

import { bandColor } from "@/lib/utils";

export function MetabolicHealthScore({ score, band }: { score: number; band: string }) {
  const clamped = Math.max(0, Math.min(100, score));
  const circumference = 2 * Math.PI * 90;
  const offset = circumference - (clamped / 100) * circumference;

  return (
    <div className="panel-glass p-8 flex flex-col items-center justify-center transition-smooth">
      <div className="text-xs uppercase tracking-wider text-slate-400 mb-4">
        Metabolic Health Score
      </div>
      
      <div className="relative w-48 h-48">
        <svg className="transform -rotate-90 w-48 h-48" viewBox="0 0 200 200">
          {/* Background circle */}
          <circle
            cx="100"
            cy="100"
            r="90"
            fill="none"
            stroke="rgba(148, 163, 184, 0.1)"
            strokeWidth="12"
          />
          
          {/* Progress circle with gradient */}
          <defs>
            <linearGradient id="scoreGradient" x1="0%" y1="0%" x2="100%" y2="100%">
              <stop offset="0%" stopColor="#00ff88" />
              <stop offset="100%" stopColor="#00cc66" />
            </linearGradient>
          </defs>
          <circle
            cx="100"
            cy="100"
            r="90"
            fill="none"
            stroke="url(#scoreGradient)"
            strokeWidth="12"
            strokeLinecap="round"
            strokeDasharray={circumference}
            strokeDashoffset={offset}
            className="transition-all duration-1000 ease-out"
            style={{ filter: "drop-shadow(0 0 8px rgba(0, 255, 136, 0.6))" }}
          />
        </svg>
        
        {/* Center content */}
        <div className="absolute inset-0 flex flex-col items-center justify-center">
          <div className="text-5xl font-bold tabular-nums text-electric">
            {clamped.toFixed(0)}
          </div>
          <div className="text-sm text-slate-400 mt-1">out of 100</div>
        </div>
      </div>
      
      <div className={`mt-4 font-semibold uppercase text-sm tracking-wide ${bandColor(band)}`}>
        {band}
      </div>
      <div className="text-xs text-slate-500 mt-1">7-day rolling average</div>
    </div>
  );
}
