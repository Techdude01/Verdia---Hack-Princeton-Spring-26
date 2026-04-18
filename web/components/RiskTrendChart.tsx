"use client";

import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from "recharts";

type TrendData = {
  t: string;
  score: number;
  band: string;
}[];

export function RiskTrendChart({ trends }: { trends: TrendData }) {
  const chartData = trends.map((item) => ({
    date: new Date(item.t).toLocaleDateString(undefined, { month: "short", day: "numeric" }),
    score: Math.round(item.score * 100) / 100,
  }));

  return (
    <div className="panel-glass p-6 transition-smooth">
      <div className="text-xs uppercase tracking-wider text-slate-400 mb-4">
        30-Day Risk Trend
      </div>
      
      <div className="h-48">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={chartData}>
            <defs>
              <linearGradient id="lineGradient" x1="0" y1="0" x2="1" y2="0">
                <stop offset="0%" stopColor="#00ff88" />
                <stop offset="100%" stopColor="#00cc66" />
              </linearGradient>
            </defs>
            <CartesianGrid stroke="rgba(148, 163, 184, 0.1)" strokeDasharray="3 3" />
            <XAxis 
              dataKey="date" 
              stroke="#64748b" 
              style={{ fontSize: "10px" }}
              tick={{ fill: "#64748b" }}
            />
            <YAxis 
              domain={[0, 100]} 
              stroke="#64748b"
              style={{ fontSize: "10px" }}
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
              stroke="url(#lineGradient)"
              strokeWidth={3}
              dot={false}
              style={{ filter: "drop-shadow(0 0 4px rgba(0, 255, 136, 0.5))" }}
            />
          </LineChart>
        </ResponsiveContainer>
      </div>
      
      <div className="text-xs text-slate-500 mt-2">
        Lower scores indicate better metabolic health
      </div>
    </div>
  );
}
