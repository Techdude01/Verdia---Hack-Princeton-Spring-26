"use client";

import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
  Label,
} from "recharts";

export function RiskDivergenceChart({
  currentPathData,
  gbPathData,
}: {
  currentPathData: { month: number; cost: number; label?: string }[];
  gbPathData: { month: number; cost: number; label?: string }[];
}) {
  // Combine data for the chart
  const combinedData = currentPathData.map((current, idx) => ({
    month: current.month,
    currentPath: current.cost,
    gbPath: gbPathData[idx]?.cost || null,
    currentLabel: current.label,
    gbLabel: gbPathData[idx]?.label,
  }));

  return (
    <div className="panel-glass p-8 transition-smooth">
      <div className="text-center mb-8">
        <h2 className="text-2xl font-bold text-slate-200 mb-2">
          Your Risk Trajectory
        </h2>
        <p className="text-slate-400 text-sm">
          Projected 18-month outcome comparison
        </p>
      </div>

      <div className="h-96">
        <ResponsiveContainer width="100%" height="100%">
          <LineChart data={combinedData} margin={{ top: 20, right: 30, left: 60, bottom: 60 }}>
            <CartesianGrid stroke="rgba(148, 163, 184, 0.1)" strokeDasharray="3 3" />
            <XAxis
              dataKey="month"
              stroke="#64748b"
              label={{ value: "Months from now", position: "insideBottom", offset: -10, fill: "#64748b" }}
              tick={{ fill: "#64748b" }}
            />
            <YAxis
              stroke="#64748b"
              label={{ value: "Annual Cost ($)", angle: -90, position: "insideLeft", fill: "#64748b" }}
              tick={{ fill: "#64748b" }}
              tickFormatter={(value) => `$${(value / 1000).toFixed(0)}k`}
            />
            <Tooltip
              contentStyle={{
                background: "rgba(15, 23, 42, 0.95)",
                border: "1px solid rgba(0, 255, 136, 0.2)",
                borderRadius: "0.5rem",
                backdropFilter: "blur(10px)",
              }}
              labelStyle={{ color: "#e2e8f0" }}
              formatter={(value: any) => [`$${value.toLocaleString()}`, ""]}
            />
            <Legend
              verticalAlign="top"
              height={36}
              iconType="line"
              wrapperStyle={{ paddingBottom: "20px" }}
            />
            <Line
              type="monotone"
              dataKey="currentPath"
              stroke="#dc2626"
              strokeWidth={3}
              name="Current Path (No GlycoBridge)"
              dot={{ fill: "#dc2626", r: 4 }}
              style={{ filter: "drop-shadow(0 0 6px rgba(220, 38, 38, 0.6))" }}
            />
            <Line
              type="monotone"
              dataKey="gbPath"
              stroke="#00ff88"
              strokeWidth={3}
              name="With GlycoBridge Program"
              dot={{ fill: "#00ff88", r: 4 }}
              style={{ filter: "drop-shadow(0 0 6px rgba(0, 255, 136, 0.6))" }}
            />
          </LineChart>
        </ResponsiveContainer>
      </div>

      <div className="mt-8 grid grid-cols-1 md:grid-cols-2 gap-6">
        <div className="p-6 bg-red-500/10 border border-red-500/30 rounded-lg">
          <div className="text-xs uppercase tracking-wider text-red-400 mb-2">
            Current Path
          </div>
          <div className="text-2xl font-bold text-red-400 mb-1">
            ESRD in 18 months
          </div>
          <div className="text-xl text-red-300">
            $94,000/year
          </div>
          <div className="text-sm text-slate-400 mt-2">
            Without behavior modification
          </div>
        </div>

        <div className="p-6 bg-electric/10 border border-electric/30 rounded-lg">
          <div className="text-xs uppercase tracking-wider text-electric mb-2">
            Your Path With GlycoBridge
          </div>
          <div className="text-2xl font-bold text-electric mb-1">
            Risk reduced 40%
          </div>
          <div className="text-xl text-electric">
            Saving $67,000
          </div>
          <div className="text-sm text-slate-400 mt-2">
            With verified compliance
          </div>
        </div>
      </div>
    </div>
  );
}
