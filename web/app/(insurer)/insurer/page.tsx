"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { UserButton } from "@clerk/nextjs";

import { useApi } from "@/lib/api";
import { useSocket } from "@/lib/socket";
import { CohortRiskHeatmap } from "@/components/CohortRiskHeatmap";
import { MLRChart } from "@/components/MLRChart";
import { bandColor, formatCents } from "@/lib/utils";

type Cohort = {
  member_count: number;
  avg_rolling_score: number;
  band_counts: { normal: number; prediabetic: number; diabetic: number };
  baseline_claims_cents: number;
  projected_claims_cents: number;
  projected_savings_cents: number;
  mlr_delta_pct: number;
};

type Member = {
  id: number;
  email: string | null;
  profile: any;
  rolling_score: number | null;
  risk_band: string | null;
  adjusted_premium_cents: number;
  baseline_premium_cents: number;
};

export default function InsurerDashboard() {
  const { request, userId } = useApi();
  const [cohort, setCohort] = useState<Cohort | null>(null);
  const [members, setMembers] = useState<Member[]>([]);

  const load = useCallback(async () => {
    try {
      const [c, m] = await Promise.all([
        request<Cohort>("/insurer/cohort"),
        request<{ items: Member[] }>("/insurer/members"),
      ]);
      setCohort(c);
      setMembers(m.items);
    } catch (e) {
      console.error(e);
    }
  }, [request]);

  useEffect(() => {
    load();
  }, [load]);

  const socketRef = useSocket(userId ? { user_id: userId, role: "insurer" } : null);
  useEffect(() => {
    const s = socketRef.current;
    if (!s) return;
    const handler = () => load();
    s.on("cohort_member_update", handler);
    s.on("cohort_update", handler);
    return () => {
      s.off("cohort_member_update", handler);
      s.off("cohort_update", handler);
    };
  }, [socketRef, load]);

  if (!cohort) return <div className="p-10 text-slate-400">Loading…</div>;

  return (
    <main className="min-h-screen px-6 py-8 max-w-7xl mx-auto">
      <header className="flex items-center justify-between">
        <div>
          <div className="text-2xl font-semibold tracking-tight">
            Metabolic <span className="text-emerald-400">Circuit Breaker</span>
          </div>
          <div className="text-slate-400 text-sm mt-1">Insurer — cohort view</div>
        </div>
        <div className="flex items-center gap-4">
          <Link href="/insurer/claims" className="text-sky-400 hover:text-sky-300 text-sm">
            Claims log →
          </Link>
          <Link href="/dashboard" className="text-slate-400 hover:text-slate-200 text-sm">
            Patient view
          </Link>
          <UserButton />
        </div>
      </header>

      <div className="mt-6 grid grid-cols-1 md:grid-cols-3 gap-5">
        <div className="panel p-6">
          <div className="text-xs uppercase tracking-wider text-slate-400">Projected savings</div>
          <div className="text-4xl font-bold mt-2 text-emerald-400 tabular-nums">
            {formatCents(cohort.projected_savings_cents)}
          </div>
          <div className="text-slate-400 text-sm mt-1">annual, cohort-wide</div>
        </div>
        <div className="panel p-6">
          <div className="text-xs uppercase tracking-wider text-slate-400">Avg rolling score</div>
          <div className="text-4xl font-bold mt-2 tabular-nums">
            {cohort.avg_rolling_score.toFixed(1)}
          </div>
          <div className="text-slate-400 text-sm mt-1">0 = best · 100 = worst</div>
        </div>
        <div className="panel p-6">
          <div className="text-xs uppercase tracking-wider text-slate-400">MLR delta</div>
          <div className="text-4xl font-bold mt-2 text-emerald-400 tabular-nums">
            −{cohort.mlr_delta_pct.toFixed(2)}pp
          </div>
          <div className="text-slate-400 text-sm mt-1">projected vs baseline</div>
        </div>
      </div>

      <div className="mt-5 grid grid-cols-1 lg:grid-cols-2 gap-5">
        <CohortRiskHeatmap bandCounts={cohort.band_counts} total={cohort.member_count} />
        <MLRChart
          baselineCents={cohort.baseline_claims_cents}
          projectedCents={cohort.projected_claims_cents}
          mlrDelta={cohort.mlr_delta_pct}
        />
      </div>

      <div className="mt-5 panel overflow-hidden">
        <div className="px-5 py-3 text-xs uppercase tracking-wider text-slate-400 border-b border-[var(--border)]">
          Members
        </div>
        <div className="divide-y divide-[var(--border)]">
          {members.map((m) => (
            <div key={m.id} className="px-5 py-3 flex items-center gap-4 text-sm">
              <div className="flex-1 truncate">{m.email || `member-${m.id}`}</div>
              <div className="text-slate-400 w-28 tabular-nums">
                A1C {m.profile?.baseline_A1C ?? "—"}
              </div>
              <div className="tabular-nums w-16 text-right">
                {m.rolling_score !== null ? m.rolling_score.toFixed(1) : "—"}
              </div>
              <div className={`w-28 text-right uppercase text-xs ${bandColor(m.risk_band)}`}>
                {m.risk_band || "—"}
              </div>
              <div className="w-28 text-right tabular-nums">
                {formatCents(m.adjusted_premium_cents)}
              </div>
            </div>
          ))}
        </div>
      </div>
    </main>
  );
}
