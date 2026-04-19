"use client";

import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import type { RiskLevel } from "@/lib/verdia";

function riskColor(level: RiskLevel) {
  if (level === "low") return "var(--risk-low)";
  if (level === "high") return "var(--risk-high)";
  return "var(--risk-med)";
}

export function TrendChart({
  data,
  compact = false,
  dataKey = "score",
  risk = "medium",
}: {
  data: Array<Record<string, number | string>>;
  compact?: boolean;
  dataKey?: string;
  risk?: RiskLevel;
}) {
  const stroke = riskColor(risk);
  return (
    <div className="chart-shell">
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={data}>
          <defs>
            <linearGradient id={`trend-${dataKey}`} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={stroke} stopOpacity={0.3} />
              <stop offset="100%" stopColor={stroke} stopOpacity={0} />
            </linearGradient>
          </defs>
          {compact ? null : <CartesianGrid stroke="rgba(15, 23, 42, 0.08)" vertical={false} />}
          <XAxis
            dataKey="label"
            hide={compact}
            axisLine={false}
            tickLine={false}
            tick={{ fill: "var(--color-ink-muted)", fontSize: 12 }}
            interval="preserveStartEnd"
            minTickGap={48}
            tickMargin={8}
          />
          <YAxis
            hide={compact}
            axisLine={false}
            tickLine={false}
            tick={{ fill: "var(--color-ink-muted)", fontSize: 12 }}
          />
          <Tooltip
            cursor={{ stroke: "rgba(15, 23, 42, 0.06)" }}
            contentStyle={{
              borderRadius: 8,
              background: "rgba(255,255,255,0.94)",
              border: "1px solid rgba(15,23,42,0.08)",
              boxShadow: "0 14px 30px rgba(15, 23, 42, 0.1)",
            }}
          />
          <Area
            type="monotone"
            dataKey={dataKey}
            stroke={stroke}
            strokeWidth={2.5}
            fill={`url(#trend-${dataKey})`}
            animationDuration={800}
            dot={false}
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}
