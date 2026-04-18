export type AppRole = "patient" | "insurer";
export type RiskLevel = "low" | "medium" | "high";

export type PatientDashboardResponse = {
  user: {
    id: number;
    email: string | null;
    profile: Record<string, unknown> | null;
    baseline_premium_cents: number;
  };
  rolling: { score: number; risk_band: string; computed_at: string | null };
  premium: { baseline_cents: number; adjusted_cents: number; credit_cents: number };
  events: FoodEvent[];
};

export type PatientTrendResponse = {
  scores: { t: string; score: number; band: string }[];
  premiums: { t: string; adjusted_cents: number }[];
};

export type FoodEvent = {
  id: number;
  item_name: string;
  merchant?: string | null;
  quantity: number;
  source: string;
  occurred_at: string;
  score?: number | null;
  glycemic_impact?: string | null;
  reasoning?: string | null;
  model?: string | null;
};

export type CohortResponse = {
  member_count: number;
  avg_rolling_score: number;
  band_counts: { normal: number; prediabetic: number; diabetic: number };
  baseline_claims_cents: number;
  projected_claims_cents: number;
  projected_savings_cents: number;
  mlr_delta_pct: number;
};

export type InsurerMember = {
  id: number;
  email: string | null;
  profile: Record<string, unknown> | null;
  rolling_score: number | null;
  risk_band: string | null;
  adjusted_premium_cents: number;
  baseline_premium_cents: number;
};

export type ClaimRecord = {
  id: number;
  member_id: number;
  member_email: string | null;
  credit_cents: number;
  adjusted_premium_cents: number;
  period_start: string;
  period_end: string;
  created_at: string;
  edi835: Record<string, unknown> | null;
};

export function cnRiskFromBand(band?: string | null): RiskLevel {
  if (band === "diabetic") return "high";
  if (band === "prediabetic") return "medium";
  return "low";
}

export function riskFromScore(score: number): RiskLevel {
  if (score >= 68) return "high";
  if (score >= 38) return "medium";
  return "low";
}

export function deltaFromScore(score?: number | null): number {
  if (score == null) return 0;
  const delta = (score - 50) / 9.5;
  return Math.round(delta * 10) / 10;
}

export function formatCurrency(cents: number, opts: { sign?: boolean } = {}) {
  const abs = Math.abs(cents) / 100;
  const prefix = opts.sign ? (cents > 0 ? "+" : cents < 0 ? "-" : "") : cents < 0 ? "-" : "";
  return `${prefix}$${abs.toLocaleString(undefined, {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`;
}

export function formatTimestamp(value: string) {
  return new Date(value).toLocaleString("en-US", {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
    timeZone: "UTC",
    timeZoneName: "short",
  });
}

export function formatDate(value: string) {
  return new Date(value).toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    timeZone: "UTC",
  });
}

export function toChartSeries(scores: PatientTrendResponse["scores"]) {
  return scores.map((item) => ({
    label: formatDate(item.t),
    score: Math.round(item.score * 10) / 10,
    risk: cnRiskFromBand(item.band),
  }));
}

export function toPremiumSeries(premiums: PatientTrendResponse["premiums"]) {
  return premiums.map((item) => ({
    label: formatDate(item.t),
    premium: Math.round(item.adjusted_cents) / 100,
  }));
}

export function buildPreviewTrend(base: number, count = 7) {
  return Array.from({ length: count }, (_, index) => ({
    label: `D${index + 1}`,
    score: Math.max(8, Math.min(92, base + Math.sin(index * 1.4) * 6 + index * -0.8)),
  }));
}

export function buildMemberTrend(member: InsurerMember) {
  const baseline = member.rolling_score ?? 56;
  return Array.from({ length: 8 }, (_, index) => ({
    label: `W${index + 1}`,
    score: Math.max(10, Math.min(95, baseline + (index - 3) * 1.2 + Math.cos(index) * 4)),
  }));
}

export function buildContributionFactors(events: FoodEvent[]) {
  const highest = events.slice(0, 3);
  const defaults = [
    { label: "Late-night fast food", weight: 42, icon: "🍟" },
    { label: "Sugar load variance", weight: 31, icon: "🧃" },
    { label: "Recovery meals", weight: 27, icon: "🥗" },
  ];

  if (!highest.length) return defaults;

  return highest.map((event, index) => ({
    label: event.item_name,
    weight: Math.max(16, 42 - index * 9),
    icon: event.glycemic_impact === "high" ? "⚠" : event.glycemic_impact === "low" ? "✓" : "◌",
  }));
}

export function groupBandCounts(members: InsurerMember[]) {
  return members.reduce(
    (acc, member) => {
      const risk = cnRiskFromBand(member.risk_band);
      acc[risk] += 1;
      return acc;
    },
    { low: 0, medium: 0, high: 0 },
  );
}

export function premiumDelta(member: InsurerMember) {
  return member.adjusted_premium_cents - member.baseline_premium_cents;
}
