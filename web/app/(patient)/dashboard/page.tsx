"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { UserButton } from "@clerk/nextjs";
import { Activity, Shield, TrendingUp } from "lucide-react";

import { useApi } from "@/lib/api";
import { useSocket } from "@/lib/socket";
import { MetabolicHealthScore } from "@/components/MetabolicHealthScore";
import { InsuranceCreditCounter } from "@/components/InsuranceCreditCounter";
import { RiskTrendChart } from "@/components/RiskTrendChart";
import { FoodPurchaseFeed } from "@/components/FoodPurchaseFeed";

type DashboardData = {
  user: { id: number; email: string | null; profile: any; baseline_premium_cents: number };
  rolling: { score: number; risk_band: string; computed_at: string | null };
  premium: { baseline_cents: number; adjusted_cents: number; credit_cents: number };
  events: any[];
};

type TrendsData = {
  scores: { t: string; score: number; band: string }[];
  premiums: { t: string; adjusted_cents: number }[];
};

export default function PatientDashboard() {
  const { request } = useApi();
  const [data, setData] = useState<DashboardData | null>(null);
  const [trends, setTrends] = useState<TrendsData | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const [dashboardData, trendsData] = await Promise.all([
        request<DashboardData>("/patient/dashboard"),
        request<TrendsData>("/patient/trends?days=30"),
      ]);
      setData(dashboardData);
      setTrends(trendsData);
    } catch (e: any) {
      setErr(e.message || "Failed to load");
    }
  }, [request]);

  useEffect(() => {
    load();
  }, [load]);

  const socketRef = useSocket(
    data ? { user_id: data.user.id, role: "patient" } : null
  );

  useEffect(() => {
    const s = socketRef.current;
    if (!s) return;
    const handler = () => load();
    s.on("score_update", handler);
    return () => {
      s.off("score_update", handler);
    };
  }, [socketRef, load]);

  if (err) {
    return (
      <div className="p-10 text-red-400">
        Error loading dashboard: {err}
        <div className="mt-4 text-slate-400 text-sm">
          Make sure the API is running and your Clerk JWT issuer is configured.
        </div>
      </div>
    );
  }
  if (!data || !trends) return <div className="p-10 text-slate-400">Loading…</div>;

  return (
    <main className="min-h-screen px-6 py-8 max-w-7xl mx-auto">
      <Header email={data.user.email} />

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6 mt-8">
        <MetabolicHealthScore score={data.rolling.score} band={data.rolling.risk_band} />
        <InsuranceCreditCounter
          creditCents={data.premium.credit_cents}
          baselineCents={data.premium.baseline_cents}
          adjustedCents={data.premium.adjusted_cents}
        />
        <RiskTrendChart trends={trends.scores} />
      </div>

      <div className="mt-8">
        <FoodPurchaseFeed events={data.events} />
      </div>
    </main>
  );
}

function Header({ email }: { email: string | null }) {
  return (
    <header className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
      <div>
        <div className="text-3xl font-semibold tracking-tight">
          Metabolic <span className="text-electric">Circuit Breaker</span>
        </div>
        <div className="text-slate-400 text-sm mt-1">Patient Dashboard — {email}</div>
      </div>
      <div className="flex items-center gap-3">
        <Link
          href="/dashboard/risk-trajectory"
          className="flex items-center gap-2 px-4 py-2 bg-electric/10 border border-electric/30 rounded-lg hover:bg-electric/20 transition-colors text-sm font-medium text-electric"
        >
          <TrendingUp className="w-4 h-4" />
          Risk Trajectory
        </Link>
        <Link
          href="/dashboard/privacy"
          className="flex items-center gap-2 px-4 py-2 bg-white/5 border border-white/10 rounded-lg hover:bg-white/10 transition-colors text-sm text-slate-300"
        >
          <Shield className="w-4 h-4" />
          Privacy
        </Link>
        <Link
          href="/dashboard/trends"
          className="flex items-center gap-2 px-4 py-2 bg-white/5 border border-white/10 rounded-lg hover:bg-white/10 transition-colors text-sm text-slate-300"
        >
          <Activity className="w-4 h-4" />
          Trends
        </Link>
        <Link href="/insurer" className="text-slate-400 hover:text-slate-200 text-sm">
          Insurer view
        </Link>
        <UserButton />
      </div>
    </header>
  );
}
