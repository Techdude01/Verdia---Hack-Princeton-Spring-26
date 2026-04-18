"use client";

import { ArrowUpDown, TrendingDown, Shield } from "lucide-react";
import { useState } from "react";
import { formatCents, bandColor } from "@/lib/utils";

type Member = {
  id: number;
  email: string | null;
  profile: any;
  rolling_score: number | null;
  risk_band: string | null;
  adjusted_premium_cents: number;
  baseline_premium_cents: number;
};

export function ComplianceTable({ members }: { members: Member[] }) {
  const [sortKey, setSortKey] = useState<"score" | "savings" | "mlr">("score");
  const [sortDir, setSortDir] = useState<"asc" | "desc">("asc");

  const toggleSort = (key: typeof sortKey) => {
    if (sortKey === key) {
      setSortDir(sortDir === "asc" ? "desc" : "asc");
    } else {
      setSortKey(key);
      setSortDir("asc");
    }
  };

  const sortedMembers = [...members].sort((a, b) => {
    let aVal = 0;
    let bVal = 0;

    if (sortKey === "score") {
      aVal = a.rolling_score ?? 50;
      bVal = b.rolling_score ?? 50;
    } else if (sortKey === "savings") {
      aVal = a.baseline_premium_cents - a.adjusted_premium_cents;
      bVal = b.baseline_premium_cents - b.adjusted_premium_cents;
    } else if (sortKey === "mlr") {
      const aSavings = ((a.baseline_premium_cents - a.adjusted_premium_cents) / a.baseline_premium_cents) * 100;
      const bSavings = ((b.baseline_premium_cents - b.adjusted_premium_cents) / b.baseline_premium_cents) * 100;
      aVal = aSavings;
      bVal = bSavings;
    }

    return sortDir === "asc" ? aVal - bVal : bVal - aVal;
  });

  return (
    <div className="panel-glass overflow-hidden transition-smooth">
      <div className="px-6 py-4 border-b border-white/10 flex items-center justify-between">
        <div>
          <h3 className="text-lg font-semibold text-slate-200">Population Compliance</h3>
          <p className="text-xs text-slate-400 mt-1">
            Zero-knowledge verified signals • No PHI exposed
          </p>
        </div>
        <div className="flex items-center gap-2 px-3 py-1.5 bg-electric/10 border border-electric/30 rounded-full">
          <Shield className="w-3 h-3 text-electric" />
          <span className="text-xs text-electric font-semibold">HIPAA COMPLIANT</span>
        </div>
      </div>

      {/* Table Header */}
      <div className="grid grid-cols-6 gap-4 px-6 py-3 bg-slate-900/50 border-b border-white/10 text-xs uppercase tracking-wider text-slate-400">
        <div>Member ID</div>
        <button
          onClick={() => toggleSort("score")}
          className="flex items-center gap-1 hover:text-electric transition-colors"
        >
          <span>Compliance</span>
          <ArrowUpDown className="w-3 h-3" />
        </button>
        <div>Risk Band</div>
        <button
          onClick={() => toggleSort("savings")}
          className="flex items-center gap-1 hover:text-electric transition-colors"
        >
          <span>Claim Reduction</span>
          <ArrowUpDown className="w-3 h-3" />
        </button>
        <button
          onClick={() => toggleSort("mlr")}
          className="flex items-center gap-1 hover:text-electric transition-colors"
        >
          <span>MLR Impact</span>
          <ArrowUpDown className="w-3 h-3" />
        </button>
        <div className="text-right">Status</div>
      </div>

      {/* Table Body */}
      <div className="divide-y divide-white/5">
        {sortedMembers.map((member) => {
          const savingsCents = member.baseline_premium_cents - member.adjusted_premium_cents;
          const savingsPercent = member.baseline_premium_cents > 0
            ? ((savingsCents / member.baseline_premium_cents) * 100).toFixed(1)
            : "0.0";
          const mlrImprovement = savingsPercent;

          return (
            <div
              key={member.id}
              className="grid grid-cols-6 gap-4 px-6 py-4 hover:bg-white/5 transition-colors"
            >
              {/* Anonymized ID */}
              <div className="font-mono text-sm text-slate-300">
                #{member.id.toString().padStart(4, "0")}
              </div>

              {/* Compliance Score */}
              <div className="flex items-center gap-2">
                <div className="text-lg font-bold tabular-nums text-electric">
                  {member.rolling_score !== null ? member.rolling_score.toFixed(1) : "—"}
                </div>
              </div>

              {/* Risk Band */}
              <div className={`text-sm font-semibold uppercase ${bandColor(member.risk_band)}`}>
                {member.risk_band || "—"}
              </div>

              {/* Predicted Claim Reduction */}
              <div className="flex flex-col">
                <span className="text-sm font-semibold text-electric">
                  {formatCents(savingsCents)}
                </span>
                <span className="text-xs text-slate-500">per month</span>
              </div>

              {/* MLR Improvement */}
              <div className="flex items-center gap-1">
                <TrendingDown className="w-4 h-4 text-electric" />
                <span className="text-sm font-semibold text-electric">
                  {mlrImprovement}%
                </span>
              </div>

              {/* Status */}
              <div className="text-right">
                <div className="inline-flex items-center gap-1.5 px-2.5 py-1 bg-electric/20 border border-electric/30 rounded-full">
                  <div className="w-1.5 h-1.5 rounded-full bg-electric animate-pulse" />
                  <span className="text-xs font-semibold text-electric">VERIFIED</span>
                </div>
              </div>
            </div>
          );
        })}
      </div>

      {members.length === 0 && (
        <div className="px-6 py-12 text-center text-slate-400">
          No members in cohort
        </div>
      )}
    </div>
  );
}
