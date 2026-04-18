"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { UserButton } from "@clerk/nextjs";
import { Shield, TrendingDown, Users } from "lucide-react";

import { useApi } from "@/lib/api";
import { useSocket } from "@/lib/socket";
import { CohortRiskHeatmap } from "@/components/CohortRiskHeatmap";
import { MLRChart } from "@/components/MLRChart";
import { ComplianceTable } from "@/components/ComplianceTable";
import { formatCents } from "@/lib/utils";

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
      <header className="flex flex-col md:flex-row md:items-center md:justify-between gap-4 mb-8">
        <div>
          <div className="text-3xl font-semibold tracking-tight">
            Metabolic <span className="text-electric">Circuit Breaker</span>
          </div>
          <div className="text-slate-400 text-sm mt-1 flex items-center gap-2">
            <Shield className="w-3 h-3 text-electric" />
            Insurer Dashboard — Zero-Knowledge Verified
          </div>
        </div>
        <div className="flex items-center gap-3">
          <Link href="/insurer/claims" className="text-electric hover:text-electric-hover text-sm font-medium">
            Claims log →
          </Link>
          <Link href="/dashboard" className="text-slate-400 hover:text-slate-200 text-sm">
            Patient view
          </Link>
          <UserButton />
        </div>
      </header>

      {/* Key Metrics */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mb-8">
        <div className="panel-glass p-6 transition-smooth">
          <div className="text-xs uppercase tracking-wider text-slate-400 flex items-center gap-2 mb-3">
            <TrendingDown className="w-4 h-4 text-electric" />
            Projected Savings
          </div>
          <div className="text-4xl font-bold text-electric tabular-nums glow-electric">
            {formatCents(cohort.projected_savings_cents)}
          </div>
          <div className="text-slate-400 text-sm mt-2">annual, cohort-wide</div>
        </div>

        <div className="panel-glass p-6 transition-smooth">
          <div className="text-xs uppercase tracking-wider text-slate-400 flex items-center gap-2 mb-3">
            <Users className="w-4 h-4 text-electric" />
            Avg Compliance Score
          </div>
          <div className="text-4xl font-bold text-slate-200 tabular-nums">
            {cohort.avg_rolling_score.toFixed(1)}
          </div>
          <div className="text-slate-400 text-sm mt-2">0 = best · 100 = worst</div>
        </div>

        <div className="panel-glass p-6 transition-smooth">
          <div className="text-xs uppercase tracking-wider text-slate-400 mb-3">
            MLR Delta
          </div>
          <div className="text-4xl font-bold text-electric tabular-nums">
            −{cohort.mlr_delta_pct.toFixed(2)}pp
          </div>
          <div className="text-slate-400 text-sm mt-2">projected vs baseline</div>
        </div>
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 mb-8">
        <CohortRiskHeatmap bandCounts={cohort.band_counts} total={cohort.member_count} />
        <MLRChart
          baselineCents={cohort.baseline_claims_cents}
          projectedCents={cohort.projected_claims_cents}
          mlrDelta={cohort.mlr_delta_pct}
        />
      </div>

      {/* Compliance Table */}
      <ComplianceTable members={members} />
    </main>
  );
}
