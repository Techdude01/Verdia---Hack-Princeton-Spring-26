"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowLeft } from "lucide-react";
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
      <div className="flex items-center justify-between mb-8">
        <h1 className="text-3xl font-semibold tracking-tight">
          30-Day <span className="text-electric">Trends</span>
        </h1>
        <Link
          href="/dashboard"
          className="flex items-center gap-2 text-electric hover:text-electric-hover transition-colors"
        >
          <ArrowLeft className="w-4 h-4" />
          <span className="text-sm font-medium">Dashboard</span>
        </Link>
      </div>

      <div className="panel-glass p-6 mb-6 transition-smooth">
        <div className="text-xs uppercase tracking-wider text-slate-400 mb-4">
          Rolling Metabolic Score
        </div>
        <div className="h-72">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={scoreSeries}>
              <defs>
                <linearGradient id="trendGradient" x1="0" y1="0" x2="1" y2="0">
                  <stop offset="0%" stopColor="#00ff88" />
                  <stop offset="100%" stopColor="#00cc66" />
                </linearGradient>
              </defs>
              <CartesianGrid stroke="rgba(148, 163, 184, 0.1)" strokeDasharray="3 3" />
              <XAxis 
                dataKey="t" 
                stroke="#64748b" 
                style={{ fontSize: "12px" }}
                tick={{ fill: "#64748b" }}
              />
              <YAxis 
                domain={[0, 100]} 
                stroke="#64748b"
                style={{ fontSize: "12px" }}
                tick={{ fill: "#64748b" }}
              />
              <Tooltip
                contentStyle={{
                  background: "rgba(15, 23, 42, 0.95)",
                  border: "1px solid rgba(0, 255, 136, 0.2)",
                  borderRadius: "0.5rem",
                  backdropFilter: "blur(10px)",
                }}
                labelStyle={{ color: "#e2e8f0" }}
                itemStyle={{ color: "#00ff88" }}
              />
              <Line 
                type="monotone" 
                dataKey="score" 
                stroke="url(#trendGradient)" 
                strokeWidth={3} 
                dot={false}
                style={{ filter: "drop-shadow(0 0 4px rgba(0, 255, 136, 0.5))" }}
              />
            </LineChart>
          </ResponsiveContainer>
        </div>
        <div className="text-xs text-slate-500 mt-3">
          Lower scores indicate better metabolic health
        </div>
      </div>

      <div className="panel-glass p-6 transition-smooth">
        <div className="text-xs uppercase tracking-wider text-slate-400 mb-4">
          Adjusted Monthly Premium ($)
        </div>
        <div className="h-72">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={premiumSeries}>
              <defs>
                <linearGradient id="premiumGradient" x1="0" y1="0" x2="1" y2="0">
                  <stop offset="0%" stopColor="#00ff88" />
                  <stop offset="100%" stopColor="#00cc66" />
                </linearGradient>
              </defs>
              <CartesianGrid stroke="rgba(148, 163, 184, 0.1)" strokeDasharray="3 3" />
              <XAxis 
                dataKey="t" 
                stroke="#64748b"
                style={{ fontSize: "12px" }}
                tick={{ fill: "#64748b" }}
              />
              <YAxis 
                stroke="#64748b"
                style={{ fontSize: "12px" }}
                tick={{ fill: "#64748b" }}
              />
              <Tooltip
                contentStyle={{
                  background: "rgba(15, 23, 42, 0.95)",
                  border: "1px solid rgba(0, 255, 136, 0.2)",
                  borderRadius: "0.5rem",
                  backdropFilter: "blur(10px)",
                }}
                labelStyle={{ color: "#e2e8f0" }}
                itemStyle={{ color: "#00ff88" }}
              />
              <Line 
                type="monotone" 
                dataKey="dollars" 
                stroke="url(#premiumGradient)" 
                strokeWidth={3} 
                dot={false}
                style={{ filter: "drop-shadow(0 0 4px rgba(0, 255, 136, 0.5))" }}
              />
            </LineChart>
          </ResponsiveContainer>
        </div>
        <div className="text-xs text-slate-500 mt-3">
          Premium adjusts based on verified compliance behavior
        </div>
      </div>
    </main>
  );
}
