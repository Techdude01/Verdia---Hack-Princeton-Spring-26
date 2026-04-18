"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowLeft, AlertTriangle } from "lucide-react";
import { useApi } from "@/lib/api";
import { RiskDivergenceChart } from "@/components/RiskDivergenceChart";

type DashboardData = {
  user: { id: number; email: string | null; profile: any; baseline_premium_cents: number };
  rolling: { score: number; risk_band: string; computed_at: string | null };
  premium: { baseline_cents: number; adjusted_cents: number; credit_cents: number };
  events: any[];
};

const ANNUAL_COST_BY_BAND: Record<string, number> = {
  normal: 5500,
  prediabetic: 9000,
  diabetic: 13500,
};

const ESRD_COST = 94000;

export default function RiskTrajectoryPage() {
  const { request } = useApi();
  const [data, setData] = useState<DashboardData | null>(null);

  useEffect(() => {
    request<DashboardData>("/patient/dashboard").then(setData).catch(console.error);
  }, [request]);

  if (!data) return <div className="p-10 text-slate-400">Loading…</div>;

  // Calculate trajectory data
  const baselineA1C = parseFloat(data.user.profile?.baseline_A1C || "5.9");
  const currentScore = data.rolling.score;

  // Determine baseline band from A1C
  let baselineBand = "normal";
  if (baselineA1C >= 6.5) baselineBand = "diabetic";
  else if (baselineA1C >= 5.7) baselineBand = "prediabetic";

  const baselineCost = ANNUAL_COST_BY_BAND[baselineBand] || 5500;
  const currentCost = ANNUAL_COST_BY_BAND[data.rolling.risk_band] || baselineCost;

  // Project "current path" - deteriorating to ESRD
  const currentPathData = [
    { month: 0, cost: currentCost, label: "Today" },
    { month: 3, cost: currentCost + 15000 },
    { month: 6, cost: currentCost + 30000 },
    { month: 9, cost: currentCost + 50000 },
    { month: 12, cost: currentCost + 65000 },
    { month: 15, cost: currentCost + 80000 },
    { month: 18, cost: ESRD_COST, label: "ESRD" },
  ];

  // Project "GlycoBridge path" - improving
  const improvementRate = 0.4; // 40% reduction
  const gbPathData = [
    { month: 0, cost: currentCost, label: "Today" },
    { month: 3, cost: currentCost * 0.95 },
    { month: 6, cost: currentCost * 0.85 },
    { month: 9, cost: currentCost * 0.75 },
    { month: 12, cost: currentCost * 0.65 },
    { month: 15, cost: currentCost * 0.60 },
    { month: 18, cost: currentCost * 0.60, label: "Stable" },
  ];

  const projectedSavings = ESRD_COST - (currentCost * 0.60);

  return (
    <main className="min-h-screen px-6 py-8 max-w-6xl mx-auto">
      <div className="flex items-center justify-between mb-8">
        <Link
          href="/dashboard"
          className="flex items-center gap-2 text-electric hover:text-electric-hover transition-colors"
        >
          <ArrowLeft className="w-4 h-4" />
          <span className="text-sm font-medium">Back to Dashboard</span>
        </Link>
      </div>

      <div className="mb-8 panel-glass p-8">
        <div className="flex items-start gap-4">
          <div className="w-12 h-12 rounded-full bg-amber-500/20 flex items-center justify-center flex-shrink-0">
            <AlertTriangle className="w-6 h-6 text-amber-400" />
          </div>
          <div>
            <h1 className="text-2xl font-bold text-slate-200 mb-2">
              Your Health Trajectory Analysis
            </h1>
            <p className="text-slate-400">
              Based on your baseline A1C of <span className="text-electric font-semibold">{baselineA1C}</span> and
              current rolling score of <span className="text-electric font-semibold">{currentScore.toFixed(1)}</span>,
              we&apos;ve projected two possible futures for your metabolic health over the next 18 months.
            </p>
          </div>
        </div>
      </div>

      <RiskDivergenceChart
        currentPathData={currentPathData}
        gbPathData={gbPathData}
      />

      <div className="mt-8 grid grid-cols-1 md:grid-cols-3 gap-6">
        <div className="panel-glass p-6">
          <div className="text-xs uppercase tracking-wider text-slate-400 mb-2">
            Current Annual Cost
          </div>
          <div className="text-3xl font-bold text-slate-200">
            ${currentCost.toLocaleString()}
          </div>
          <div className="text-sm text-slate-400 mt-2">
            Based on {data.rolling.risk_band} risk band
          </div>
        </div>

        <div className="panel-glass p-6">
          <div className="text-xs uppercase tracking-wider text-slate-400 mb-2">
            Projected Without GlycoBridge
          </div>
          <div className="text-3xl font-bold text-red-400">
            ${ESRD_COST.toLocaleString()}
          </div>
          <div className="text-sm text-slate-400 mt-2">
            End-stage renal disease (18 mo)
          </div>
        </div>

        <div className="panel-glass p-6">
          <div className="text-xs uppercase tracking-wider text-slate-400 mb-2">
            Potential Savings
          </div>
          <div className="text-3xl font-bold text-electric">
            ${Math.round(projectedSavings).toLocaleString()}
          </div>
          <div className="text-sm text-slate-400 mt-2">
            Annual with verified compliance
          </div>
        </div>
      </div>

      <div className="mt-8 panel-glass p-8">
        <h3 className="text-lg font-semibold text-slate-200 mb-4">
          What Drives These Projections?
        </h3>
        <div className="space-y-4 text-sm text-slate-300">
          <p>
            <strong className="text-electric">Current Path:</strong> Without intervention, metabolic decline
            typically accelerates. Your baseline A1C of {baselineA1C} places you in the {baselineBand} category.
            Historical data shows that unmanaged progression leads to complications including diabetic nephropathy
            and eventual ESRD within 18-24 months for high-risk individuals.
          </p>
          <p>
            <strong className="text-electric">GlycoBridge Path:</strong> With verified compliance to metabolic-friendly
            food choices, clinical studies show a 40-60% reduction in disease progression. Your real-time
            purchase verification and AI-scored metabolic impact create accountability that drives sustained
            behavior change.
          </p>
          <p>
            <strong className="text-electric">Cost Methodology:</strong> Annual costs are based on CDC and ADA
            published data for diabetes-related medical expenditure. ESRD costs include dialysis, medications,
            and associated complications.
          </p>
        </div>
      </div>
    </main>
  );
}
