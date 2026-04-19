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
  knot: {
    connected: boolean;
    connection_status?: string | null;
    merchant_id: number | null;
    merchant_name: string | null;
    recent_transactions: MerchantTransaction[];
  };
  events: FoodEvent[];
};

export type MerchantTransaction = FoodEvent & {
  source_ref?: string | null;
  unit_price_cents?: number | null;
  transaction_id?: string | number | null;
};

export type PatientTrendResponse = {
  scores: { t: string; score: number; band: string }[];
  premiums: { t: string; adjusted_cents: number }[];
};

export type ScoringStatus = "pending" | "scoring" | "scored" | "failed";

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
  scoring_status?: ScoringStatus | null;
};

export type CohortResponse = {
  member_count: number;
  avg_rolling_score: number;
  band_counts: { normal: number; prediabetic: number; diabetic: number };
  premium_revenue_cents: number;
  baseline_claims_cents: number;
  projected_claims_cents: number;
  projected_savings_cents: number;
  net_margin_cents: number;
  mlr_delta_pct: number;
};

export type CohortFinancials = {
  premiumRevenueCents: number;
  projectedClaimsCents: number;
  baselineClaimsCents: number;
  netMarginCents: number;
  baselineMarginCents: number;
  marginUpliftCents: number;
  lossRatioPct: number;
  baselineLossRatioPct: number;
  lossRatioDeltaPct: number;
  perMemberMarginCents: number;
  highRiskShare: number;
  scoreDeltaVsNeutral: number;
};

const NEUTRAL_SCORE = 50;

/**
 * Derives demo-ready financial KPIs from the raw cohort projection. The
 * backend already returns premium revenue and net margin; this helper layers
 * in the per-member, loss-ratio, and risk-mix views the insurer dashboard
 * surfaces alongside them.
 */
export function buildCohortFinancials(cohort: CohortResponse): CohortFinancials {
  const premium = Math.max(cohort.premium_revenue_cents, 0);
  const baselineMargin = premium - cohort.baseline_claims_cents;
  const lossRatio = premium > 0 ? (cohort.projected_claims_cents / premium) * 100 : 0;
  const baselineLossRatio = premium > 0 ? (cohort.baseline_claims_cents / premium) * 100 : 0;
  const members = Math.max(cohort.member_count, 1);
  return {
    premiumRevenueCents: premium,
    projectedClaimsCents: cohort.projected_claims_cents,
    baselineClaimsCents: cohort.baseline_claims_cents,
    netMarginCents: cohort.net_margin_cents,
    baselineMarginCents: baselineMargin,
    marginUpliftCents: cohort.net_margin_cents - baselineMargin,
    lossRatioPct: Math.round(lossRatio * 10) / 10,
    baselineLossRatioPct: Math.round(baselineLossRatio * 10) / 10,
    lossRatioDeltaPct: Math.round((baselineLossRatio - lossRatio) * 10) / 10,
    perMemberMarginCents: Math.round(cohort.net_margin_cents / members),
    highRiskShare: Math.round((cohort.band_counts.diabetic / members) * 1000) / 10,
    scoreDeltaVsNeutral: Math.round((cohort.avg_rolling_score - NEUTRAL_SCORE) * 10) / 10,
  };
}

/**
 * Compact currency for KPI cards: $5.94M, $254K, $7.5K, $812. Always positive
 * formatting; pair with sign indicators in the UI when needed.
 */
export function formatCompactCurrency(cents: number): string {
  const dollars = Math.abs(cents) / 100;
  if (dollars >= 1_000_000) return `$${(dollars / 1_000_000).toFixed(2)}M`;
  if (dollars >= 10_000) return `$${(dollars / 1_000).toFixed(0)}K`;
  if (dollars >= 1_000) return `$${(dollars / 1_000).toFixed(1)}K`;
  return `$${dollars.toLocaleString(undefined, { maximumFractionDigits: 0 })}`;
}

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

/**
 * Backend serializes naive UTC datetimes via `.isoformat()`, which produces
 * strings like `"2026-04-19T15:30:00.123456"` with no timezone designator.
 * JS engines parse those as local time, which shifts samples across the
 * calendar boundary in some timezones. Force UTC interpretation so date /
 * time formatters and day-key checks all agree.
 */
function parseInstant(value: string): Date {
  const hasTimezone = /(?:Z|[+-]\d{2}:?\d{2})$/.test(value);
  return new Date(hasTimezone ? value : `${value}Z`);
}

export function formatTimestamp(value: string) {
  return parseInstant(value).toLocaleString("en-US", {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
    timeZone: "UTC",
    timeZoneName: "short",
  });
}

export function formatDate(value: string) {
  return parseInstant(value).toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    timeZone: "UTC",
  });
}

export function formatTime(value: string) {
  return parseInstant(value).toLocaleTimeString("en-US", {
    hour: "numeric",
    minute: "2-digit",
    timeZone: "UTC",
  });
}

const DAY_MS = 86_400_000;
const HOUR_MS = 3_600_000;

function utcDayKey(date: Date): string {
  return `${date.getUTCFullYear()}-${date.getUTCMonth()}-${date.getUTCDate()}`;
}

/**
 * Build chart series for the rolling-score trend.
 *
 * Strategy:
 * - Filter samples to the requested window (`days`).
 * - Keep every UserScore sample (one per scored event — manual and Knot
 *   alike) so the line shows real intra-day movement instead of collapsing
 *   to one point per day.
 * - When the earliest real sample is well after the window start, anchor a
 *   neutral baseline (50) at the window start. This makes the 7D and 30D
 *   toggles produce visually distinct curves even when every real sample
 *   is clustered into today.
 * - Each point also carries `tMs` (numeric epoch ms) so `TrendChart` can
 *   render a true numeric time axis. Ticks then space evenly across the
 *   window instead of one tick per data point — which previously caused
 *   "Apr 19, Apr 19, Apr 19, …" duplication when hundreds of samples fell
 *   on the same UTC day.
 */
export function toChartSeries(
  scores: PatientTrendResponse["scores"],
  opts: { days?: number } = {},
) {
  const items = scores
    .map((item) => ({ item, parsed: parseInstant(item.t) }))
    .sort((a, b) => a.parsed.getTime() - b.parsed.getTime());
  const now = Date.now();
  const cutoffMs = opts.days ? now - opts.days * DAY_MS : 0;
  const inWindow = items.filter(({ parsed }) => parsed.getTime() >= cutoffMs);
  if (inWindow.length === 0) return [];
  const earliestSampleMs = inWindow[0].parsed.getTime();
  const needsBaselineAnchor = Boolean(opts.days) && earliestSampleMs - cutoffMs > HOUR_MS;
  const points: { item: PatientTrendResponse["scores"][number]; parsed: Date }[] = [];
  if (needsBaselineAnchor) {
    const anchorDate = new Date(cutoffMs);
    points.push({
      parsed: anchorDate,
      item: { t: anchorDate.toISOString(), score: 50, band: "normal" },
    });
  }
  points.push(...inWindow);
  const uniqueDays = new Set(points.map(({ parsed }) => utcDayKey(parsed)));
  const useTimeLabels = uniqueDays.size <= 1;
  return points.map(({ item, parsed }) => ({
    label: useTimeLabels ? formatTime(item.t) : formatDate(item.t),
    score: Math.round(item.score * 10) / 10,
    risk: cnRiskFromBand(item.band),
    t: item.t,
    tMs: parsed.getTime(),
  }));
}

export function toPremiumSeries(premiums: PatientTrendResponse["premiums"]) {
  return premiums.map((item) => {
    const parsed = parseInstant(item.t);
    return {
      label: formatDate(item.t),
      premium: Math.round(item.adjusted_cents) / 100,
      t: item.t,
      tMs: parsed.getTime(),
    };
  });
}

export function buildPreviewTrend(base: number, count = 7) {
  return Array.from({ length: count }, (_, index) => ({
    label: `D${index + 1}`,
    score: Math.max(8, Math.min(92, base + Math.sin(index * 1.4) * 6 + index * -0.8)),
  }));
}

export function buildMemberTrend(member: InsurerMember) {
  const baseline = member.rolling_score ?? 56;
  const phase = (member.id % 17) * 0.37;
  const amplitude = 2.6 + ((member.id % 5) * 0.55);
  const slope = ((member.id % 7) - 3) * 0.22;
  return Array.from({ length: 8 }, (_, index) => ({
    label: `W${index + 1}`,
    score: Math.max(
      10,
      Math.min(
        95,
        baseline +
          (index - 3.5) * slope +
          Math.sin(index * 0.95 + phase) * amplitude +
          Math.cos(index * 0.52 + phase * 0.6) * 1.6,
      ),
    ),
  }));
}

/**
 * Mirror of api/app/scoring/rules.py constants. Keep in sync.
 * weight(event) = exp(-hoursAgo / DECAY_HOURS) over a 7-day window.
 */
const ROLLING_WINDOW_DAYS = 7;
const DECAY_HOURS = 72;

export type ContributionFactor = {
  label: string;
  weight: number;
  icon: string;
  share: number;
  score: number;
  occurredAt: string;
  merchant: string | null;
  source: string;
};

export type ContributionSummary = {
  factors: ContributionFactor[];
  eventCount: number;
  rollingScore: number;
};

function pickIcon(score: number, glycemicImpact?: string | null): string {
  if (glycemicImpact === "high" || score >= 68) return "⚠";
  if (glycemicImpact === "low" || score < 38) return "✓";
  return "◌";
}

/**
 * Real per-event contribution to the rolling metabolic score.
 *
 * The rolling score is `Σ(w_i × s_i) / Σ w_i` where `w_i = exp(-hoursAgo_i / 72)`
 * and `s_i ∈ [0, 100]`. Each event's share of the rolling score (relative to
 * the 50-point neutral baseline so low-score events show as negative pulls)
 * is therefore proportional to `w_i × (s_i − 50)`.
 *
 * Returns the top contributors by absolute share, normalized to percent
 * weights that sum to 100. Empty when no scored events exist in the window.
 */
export function buildContributionFactors(
  events: FoodEvent[],
  options: { now?: Date; limit?: number } = {},
): ContributionFactor[] {
  return buildContributionSummary(events, options).factors;
}

/**
 * Real per-event contribution to the rolling metabolic score, plus the
 * exact rolling score the factors are explaining and the count of
 * windowed events that fed it. Mirrors the backend reducer in
 * `api/app/scoring/rules.py` so the UI surfaces the same number the
 * server-side scorer just persisted.
 */
export function buildContributionSummary(
  events: FoodEvent[],
  options: { now?: Date; limit?: number } = {},
): ContributionSummary {
  const limit = options.limit ?? 3;
  const now = options.now ?? new Date();
  const windowStart = now.getTime() - ROLLING_WINDOW_DAYS * 24 * 60 * 60 * 1000;
  const scored = events.filter(
    (event): event is FoodEvent & { score: number } =>
      typeof event.score === "number" &&
      Number.isFinite(event.score) &&
      parseInstant(event.occurred_at).getTime() >= windowStart,
  );
  if (scored.length === 0) {
    return { factors: [], eventCount: 0, rollingScore: 50 };
  }
  let weightedScoreSum = 0;
  let weightSum = 0;
  const decorated = scored.map((event) => {
    const occurredAt = parseInstant(event.occurred_at).getTime();
    const hoursAgo = Math.max(0, (now.getTime() - occurredAt) / (60 * 60 * 1000));
    const decayWeight = Math.exp(-hoursAgo / DECAY_HOURS);
    const pull = decayWeight * (event.score - 50);
    weightedScoreSum += decayWeight * event.score;
    weightSum += decayWeight;
    return { event, pull };
  });
  const rollingScore = weightSum > 0 ? weightedScoreSum / weightSum : 50;
  const ranked = [...decorated]
    .sort((a, b) => Math.abs(b.pull) - Math.abs(a.pull))
    .slice(0, limit);
  const total = ranked.reduce((sum, item) => sum + Math.abs(item.pull), 0);
  if (total === 0) {
    return { factors: [], eventCount: scored.length, rollingScore };
  }
  const factors = ranked.map(({ event, pull }) => ({
    label: event.item_name,
    weight: Math.round((Math.abs(pull) / total) * 100),
    share: pull / total,
    score: event.score,
    occurredAt: event.occurred_at,
    merchant: event.merchant ?? null,
    source: event.source,
    icon: pickIcon(event.score, event.glycemic_impact),
  }));
  return { factors, eventCount: scored.length, rollingScore };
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
