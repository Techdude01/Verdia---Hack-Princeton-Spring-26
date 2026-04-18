"use client";

import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from "recharts";

import { formatCents } from "@/lib/utils";

export function MLRChart({
  baselineCents,
  projectedCents,
  mlrDelta,
}: {
  baselineCents: number;
  projectedCents: number;
  mlrDelta: number;
}) {
  const data = [
    { scenario: "Baseline (no program)", claims: baselineCents / 100 },
    { scenario: "With Verdia program", claims: projectedCents / 100 },
  ];
  return (
    <div className="panel p-6">
      <div className="flex items-baseline justify-between">
        <div className="text-xs uppercase tracking-wider text-slate-400">
          Projected annual claims
        </div>
        <div className="text-xs text-slate-400">
          MLR delta:{" "}
          <span className={mlrDelta >= 0 ? "text-emerald-400" : "text-red-400"}>
            {mlrDelta >= 0 ? "−" : "+"}
            {Math.abs(mlrDelta).toFixed(2)}pp
          </span>
        </div>
      </div>
      <div className="h-64 mt-3">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={data}>
            <CartesianGrid stroke="#1e293b" />
            <XAxis dataKey="scenario" stroke="#94a3b8" />
            <YAxis stroke="#94a3b8" tickFormatter={(v) => `$${v.toLocaleString()}`} />
            <Tooltip
              contentStyle={{ background: "#0f172a", border: "1px solid #1e293b" }}
              formatter={(v: any) => [`$${Number(v).toLocaleString()}`, "claims"]}
            />
            <Bar dataKey="claims" fill="#34d399" />
          </BarChart>
        </ResponsiveContainer>
      </div>
      <div className="mt-4 text-slate-300 text-sm">
        Projected savings:{" "}
        <span className="text-emerald-400 font-semibold tabular-nums">
          {formatCents(baselineCents - projectedCents)}
        </span>{" "}
        / year
      </div>
    </div>
  );
}
