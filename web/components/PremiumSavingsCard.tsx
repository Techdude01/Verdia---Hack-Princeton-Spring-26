"use client";

import { formatCents } from "@/lib/utils";

export function PremiumSavingsCard({
  baselineCents,
  adjustedCents,
  creditCents,
}: {
  baselineCents: number;
  adjustedCents: number;
  creditCents: number;
}) {
  const saving = creditCents > 0;
  return (
    <div className="panel p-6">
      <div className="text-xs uppercase tracking-wider text-slate-400">Monthly premium</div>
      <div className="mt-3 flex items-baseline gap-3">
        <div className="text-slate-500 line-through text-lg">{formatCents(baselineCents)}</div>
        <div className="text-4xl font-bold tabular-nums">{formatCents(adjustedCents)}</div>
      </div>
      <div className={`mt-2 text-sm font-medium ${saving ? "text-emerald-400" : creditCents === 0 ? "text-slate-400" : "text-red-400"}`}>
        {saving ? "You saved " : creditCents === 0 ? "No adjustment this period " : "Surcharge applied "}
        {formatCents(Math.abs(creditCents))} this period
      </div>
      <div className="mt-3 text-xs text-slate-500">
        Adjustment based on verified 7-day metabolic score. Updates continuously as new
        purchases are ingested.
      </div>
    </div>
  );
}
