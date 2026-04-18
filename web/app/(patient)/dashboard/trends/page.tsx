"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from "recharts";

import { useApi } from "@/lib/api";

type Trends = {
  scores: { t: string; score: number; band: string }[];
  premiums: { t: string; adjusted_cents: number }[];
};

export default function TrendsPage() {
  const { request } = useApi();
  const [data, setData] = useState<Trends | null>(null);

  useEffect(() => {
    request<Trends>("/patient/trends?days=30").then(setData).catch(console.error);
  }, [request]);

  if (!data) return <div className="p-10 text-slate-400">Loading…</div>;

  const scoreSeries = data.scores.map((s) => ({
    t: new Date(s.t).toLocaleDateString(),
    score: Math.round(s.score * 100) / 100,
  }));
  const premiumSeries = data.premiums.map((p) => ({
    t: new Date(p.t).toLocaleDateString(),
    dollars: p.adjusted_cents / 100,
  }));

  return (
    <main className="min-h-screen px-6 py-8 max-w-5xl mx-auto">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold tracking-tight">30-day trends</h1>
        <Link href="/dashboard" className="text-sky-400 hover:text-sky-300 text-sm">
          ← Dashboard
        </Link>
      </div>

      <div className="panel p-5 mt-6">
        <div className="text-xs uppercase tracking-wider text-slate-400 mb-3">
          Rolling metabolic score
        </div>
        <div className="h-64">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={scoreSeries}>
              <CartesianGrid stroke="#1e293b" />
              <XAxis dataKey="t" stroke="#94a3b8" />
              <YAxis domain={[0, 100]} stroke="#94a3b8" />
              <Tooltip
                contentStyle={{ background: "#0f172a", border: "1px solid #1e293b" }}
              />
              <Line type="monotone" dataKey="score" stroke="#34d399" strokeWidth={2} dot={false} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="panel p-5 mt-5">
        <div className="text-xs uppercase tracking-wider text-slate-400 mb-3">
          Adjusted monthly premium ($)
        </div>
        <div className="h-64">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={premiumSeries}>
              <CartesianGrid stroke="#1e293b" />
              <XAxis dataKey="t" stroke="#94a3b8" />
              <YAxis stroke="#94a3b8" />
              <Tooltip
                contentStyle={{ background: "#0f172a", border: "1px solid #1e293b" }}
              />
              <Line type="monotone" dataKey="dollars" stroke="#38bdf8" strokeWidth={2} dot={false} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </div>
    </main>
  );
}
