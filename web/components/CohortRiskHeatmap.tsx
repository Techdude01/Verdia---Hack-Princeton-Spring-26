"use client";

import { bandBg } from "@/lib/utils";

export function CohortRiskHeatmap({
  bandCounts,
  total,
}: {
  bandCounts: { normal: number; prediabetic: number; diabetic: number };
  total: number;
}) {
  const bands: { key: keyof typeof bandCounts; label: string }[] = [
    { key: "normal", label: "Normal" },
    { key: "prediabetic", label: "Prediabetic" },
    { key: "diabetic", label: "Diabetic" },
  ];
  return (
    <div className="panel p-6">
      <div className="text-xs uppercase tracking-wider text-slate-400">Cohort by risk band</div>
      <div className="mt-4 space-y-3">
        {bands.map((b) => {
          const count = bandCounts[b.key];
          const pct = total > 0 ? (count / total) * 100 : 0;
          return (
            <div key={b.key}>
              <div className="flex justify-between text-sm mb-1">
                <span className="text-slate-300">{b.label}</span>
                <span className="text-slate-400 tabular-nums">
                  {count} ({pct.toFixed(0)}%)
                </span>
              </div>
              <div className="h-3 bg-[var(--panel-2)] rounded-full overflow-hidden">
                <div
                  className={`h-full ${bandBg(b.key)}`}
                  style={{ width: `${pct}%` }}
                />
              </div>
            </div>
          );
        })}
      </div>
      <div className="mt-4 text-sm text-slate-400">
        Total members: <span className="text-slate-200 tabular-nums">{total}</span>
      </div>
    </div>
  );
}
