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

const DAY_MS = 86_400_000;

function riskColor(level: RiskLevel) {
  if (level === "low") return "var(--risk-low)";
  if (level === "high") return "var(--risk-high)";
  return "var(--risk-med)";
}

type TrendDatum = Record<string, number | string>;

function hasNumericTime(data: TrendDatum[]): boolean {
  if (data.length === 0) return false;
  const first = data[0]?.tMs;
  return typeof first === "number" && Number.isFinite(first);
}

function buildEvenTicks(minMs: number, maxMs: number, target = 6): number[] {
  const span = maxMs - minMs;
  if (span <= 0) return [minMs];
  const step = span / (target - 1);
  return Array.from({ length: target }, (_, i) => Math.round(minMs + step * i));
}

function makeTickFormatter(spanMs: number) {
  const showTimeOnly = spanMs <= DAY_MS;
  return (value: number): string => {
    const d = new Date(value);
    if (showTimeOnly) {
      return d.toLocaleTimeString(undefined, { hour: "numeric", minute: "2-digit" });
    }
    return d.toLocaleDateString(undefined, { month: "short", day: "numeric" });
  };
}

export function TrendChart({
  data,
  compact = false,
  dataKey = "score",
  risk = "medium",
}: {
  data: Array<TrendDatum>;
  compact?: boolean;
  dataKey?: string;
  risk?: RiskLevel;
}) {
  const stroke = riskColor(risk);
  const useNumericTimeAxis = hasNumericTime(data);
  const tMsValues = useNumericTimeAxis
    ? data.map((d) => Number(d.tMs)).filter((n) => Number.isFinite(n))
    : [];
  const minMs = useNumericTimeAxis ? Math.min(...tMsValues) : 0;
  const maxMs = useNumericTimeAxis ? Math.max(...tMsValues) : 0;
  const ticks = useNumericTimeAxis ? buildEvenTicks(minMs, maxMs, 6) : undefined;
  const tickFormatter = useNumericTimeAxis ? makeTickFormatter(maxMs - minMs) : undefined;
  return (
    <div className={compact ? "chart-shell chart-shell--compact" : "chart-shell"}>
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={data}>
          <defs>
            <linearGradient id={`trend-${dataKey}`} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={stroke} stopOpacity={0.3} />
              <stop offset="100%" stopColor={stroke} stopOpacity={0} />
            </linearGradient>
          </defs>
          {compact ? null : <CartesianGrid stroke="rgba(15, 23, 42, 0.08)" vertical={false} />}
          {useNumericTimeAxis ? (
            <XAxis
              dataKey="tMs"
              type="number"
              scale="time"
              domain={[minMs, maxMs]}
              ticks={ticks}
              tickFormatter={tickFormatter}
              hide={compact}
              axisLine={false}
              tickLine={false}
              tick={{ fill: "var(--color-ink-muted)", fontSize: 12 }}
              tickMargin={8}
              allowDuplicatedCategory={false}
            />
          ) : (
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
          )}
          <YAxis
            hide={compact}
            axisLine={false}
            tickLine={false}
            tick={{ fill: "var(--color-ink-muted)", fontSize: 12 }}
          />
          <Tooltip
            cursor={{ stroke: "rgba(15, 23, 42, 0.06)" }}
            labelFormatter={(value) => {
              if (useNumericTimeAxis && typeof value === "number") {
                const d = new Date(value);
                return d.toLocaleString(undefined, {
                  month: "short",
                  day: "numeric",
                  hour: "numeric",
                  minute: "2-digit",
                });
              }
              return String(value);
            }}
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
