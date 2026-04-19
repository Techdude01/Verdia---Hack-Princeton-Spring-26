"use client";

import { useApi } from "@/lib/api";
import { emitLivePulse, emitLiveStatus } from "@/lib/realtime-events";
import { useSocket } from "@/lib/socket";
import {
  cnRiskFromBand,
  formatCurrency,
  PatientDashboardResponse,
  PatientTrendResponse,
  toChartSeries,
} from "@/lib/verdia";
import { AppShell } from "@/components/layout/app-shell";
import { PageTransition } from "@/components/layout/page-transition";
import { AnimatedNumber } from "@/components/ui/animated-number";
import { EventCard } from "@/components/ui/event-card";
import { RiskGauge } from "@/components/ui/risk-gauge";
import { ScoreExplainCard } from "@/components/ui/score-explain-card";
import { TrendChart } from "@/components/ui/trend-chart";
import { useToast } from "@/components/ui/toast-provider";
import { StructuralButton } from "@/components/ui/structural-button";
import { ManualFoodForm } from "@/components/ManualFoodForm";
import { KnotLinkButton } from "@/components/KnotLinkButton";
import { ProfileSetupModal } from "@/components/ProfileSetupModal";
import { AnimatePresence } from "framer-motion";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";

type DashboardState = {
  dashboard: PatientDashboardResponse;
  trends: PatientTrendResponse;
};

type ScoreUpdatePayload = {
  event_id?: number;
  rolling?: { score: number; risk_band: string };
  premium?: { baseline_cents: number; adjusted_cents: number; credit_cents: number };
  food_score?: { score: number; glycemic_impact: string; reasoning: string; model: string };
  scoring_status?: string;
  reason?: string;
  ts?: string;
};

const FILTERS = ["All", "High Impact", "Low Impact", "Recent"] as const;
const TREND_REFETCH_INTERVAL_MS = 1500;
const TREND_RANGES = [
  { label: "7D", days: 7 },
  { label: "30D", days: 30 },
  { label: "60D", days: 60 },
] as const;
type TrendRangeDays = (typeof TREND_RANGES)[number]["days"];
const TREND_FETCH_DAYS = Math.max(...TREND_RANGES.map((r) => r.days));

export default function PatientDashboard() {
  const { request } = useApi();
  const { pushToast } = useToast();
  const [state, setState] = useState<DashboardState | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [filter, setFilter] = useState<(typeof FILTERS)[number]>("All");
  const [trendRange, setTrendRange] = useState<TrendRangeDays>(7);
  const [visibleCount, setVisibleCount] = useState(6);
  const sentinelRef = useRef<HTMLDivElement | null>(null);

  const trendRefetchAtRef = useRef(0);
  const loadDashboard = useCallback(async () => {
    try {
      const [dashboard, trends] = await Promise.all([
        request<PatientDashboardResponse>("/patient/dashboard"),
        request<PatientTrendResponse>(`/patient/trends?days=${TREND_FETCH_DAYS}`),
      ]);
      const nextState = { dashboard, trends };
      setState(nextState);
      setError(null);
      trendRefetchAtRef.current = Date.now();
      return nextState;
    } catch (nextError: unknown) {
      setError(nextError instanceof Error ? nextError.message : "Failed to load dashboard");
      return null;
    }
  }, [request]);

  useEffect(() => {
    void loadDashboard();
  }, [loadDashboard]);

  const refetchTrendsIfStale = useCallback(async () => {
    const now = Date.now();
    if (now - trendRefetchAtRef.current < TREND_REFETCH_INTERVAL_MS) return;
    trendRefetchAtRef.current = now;
    try {
      const trends = await request<PatientTrendResponse>(`/patient/trends?days=${TREND_FETCH_DAYS}`);
      setState((current) => (current ? { ...current, trends } : current));
    } catch {
      /* trends are best-effort; keep prior state */
    }
  }, [request]);

  const handleLiveScoreUpdate = useCallback(
    (payload: ScoreUpdatePayload) => {
      emitLivePulse();
      setState((current) => {
        if (!current) return current;
        const dashboard = { ...current.dashboard };
        if (payload.rolling) {
          dashboard.rolling = {
            ...dashboard.rolling,
            score: payload.rolling.score,
            risk_band: payload.rolling.risk_band,
            computed_at: payload.ts ?? dashboard.rolling.computed_at,
          };
        }
        if (payload.premium) {
          dashboard.premium = {
            baseline_cents: payload.premium.baseline_cents,
            adjusted_cents: payload.premium.adjusted_cents,
            credit_cents: payload.premium.credit_cents,
          };
        }
        const patchScored = <T extends { id: number; score?: number | null; glycemic_impact?: string | null; reasoning?: string | null; model?: string | null; scoring_status?: string | null }>(
          list: T[],
        ): T[] =>
          list.map((event) =>
            event.id === payload.event_id
              ? {
                  ...event,
                  score: payload.food_score?.score ?? event.score,
                  glycemic_impact: payload.food_score?.glycemic_impact ?? event.glycemic_impact,
                  reasoning: payload.food_score?.reasoning ?? event.reasoning,
                  model: payload.food_score?.model ?? event.model,
                  scoring_status: payload.scoring_status ?? "scored",
                }
              : event,
          );
        const patchStatus = <T extends { id: number; scoring_status?: string | null; reasoning?: string | null }>(
          list: T[],
        ): T[] =>
          list.map((event) =>
            event.id === payload.event_id
              ? {
                  ...event,
                  scoring_status: payload.scoring_status,
                  reasoning:
                    payload.scoring_status === "failed"
                      ? payload.reason ?? event.reasoning
                      : event.reasoning,
                }
              : event,
          );
        if (payload.event_id != null && payload.food_score) {
          dashboard.events = patchScored(dashboard.events);
          dashboard.knot = {
            ...dashboard.knot,
            recent_transactions: patchScored(dashboard.knot.recent_transactions).filter(
              (tx) => tx.scoring_status !== "failed",
            ),
          };
        } else if (payload.event_id != null && payload.scoring_status) {
          dashboard.events = patchStatus(dashboard.events);
          dashboard.knot = {
            ...dashboard.knot,
            recent_transactions: patchStatus(dashboard.knot.recent_transactions).filter(
              (tx) => tx.scoring_status !== "failed",
            ),
          };
        }
        return { ...current, dashboard };
      });
      if (payload.rolling) {
        pushToast({
          title: "Score update",
          description: `Rolling score now ${payload.rolling.score.toFixed(0)}.`,
          tone: cnRiskFromBand(payload.rolling.risk_band),
        });
      }
      void refetchTrendsIfStale();
    },
    [pushToast, refetchTrendsIfStale],
  );

  const { socket, status } = useSocket(
    state ? { user_id: state.dashboard.user.id, role: "patient" } : null,
  );

  useEffect(() => {
    emitLiveStatus(status);
  }, [status]);

  useEffect(() => {
    if (!socket) return;
    const onScoreUpdate = (payload: ScoreUpdatePayload) => {
      handleLiveScoreUpdate(payload ?? {});
    };
    socket.on("score_update", onScoreUpdate);
    return () => {
      socket.off("score_update", onScoreUpdate);
    };
  }, [handleLiveScoreUpdate, socket]);

  useEffect(() => {
    if (!state) return;
    const isPending = (status?: string | null) =>
      status === "pending" || status === "scoring";
    const hasInFlightScoring =
      state.dashboard.events.some((event) => isPending(event.scoring_status)) ||
      state.dashboard.knot.recent_transactions.some((tx) => isPending(tx.scoring_status));
    if (!hasInFlightScoring) return;

    const interval = window.setInterval(() => {
      void loadDashboard();
    }, 4000);

    return () => window.clearInterval(interval);
  }, [loadDashboard, state]);

  const scoreSeries = useMemo(
    () => toChartSeries(state?.trends.scores ?? [], { days: trendRange }),
    [state, trendRange],
  );
  const trendDelta = useMemo(() => {
    if (scoreSeries.length < 2) return 0;
    return scoreSeries[scoreSeries.length - 1].score - scoreSeries[0].score;
  }, [scoreSeries]);

  const filteredEvents = useMemo(() => {
    const events = state?.dashboard.events ?? [];
    switch (filter) {
      case "High Impact":
        return events.filter((event) => event.glycemic_impact === "high");
      case "Low Impact":
        return events.filter((event) => event.glycemic_impact === "low");
      case "Recent":
        return events.slice(0, 6);
      default:
        return events;
    }
  }, [filter, state]);

  useEffect(() => {
    if (!sentinelRef.current) return;
    const target = sentinelRef.current;
    const observer = new IntersectionObserver((entries) => {
      if (!entries[0]?.isIntersecting) return;
      setVisibleCount((current) => current + 4);
    });
    observer.observe(target);
    return () => observer.disconnect();
  }, []);

  const visibleEvents = filteredEvents.slice(0, visibleCount);

  const profileIncomplete =
    state != null &&
    (state.dashboard.user.profile == null ||
      state.dashboard.user.profile.age == null);

  return (
    <AppShell role="patient">
      {profileIncomplete ? (
        <ProfileSetupModal onComplete={loadDashboard} />
      ) : null}
      <PageTransition>
        {!state ? <PatientDashboardSkeleton /> : null}

        {state ? (
          <>
            <section className="landing-section" id="overview">
              <div className="glass-card span-full pad-card">
                <div className="toolbar-row">
                  <div className="section-heading">
                    <div className="card-label">Patient overview</div>
                    <h1 className="section-title">Daily metabolic decisions, priced with context.</h1>
                    <p className="section-copy">
                      Watch score movement, trace each food event, and understand how verified behavior affects
                      premium adjustments.
                    </p>
                  </div>
                  <div className="hero-actions">
                    <StructuralButton href="/dashboard/trends">View trends</StructuralButton>
                    <StructuralButton href="/insurer" variant="secondary">
                      Insurer mirror
                    </StructuralButton>
                  </div>
                </div>
              </div>
            </section>

            <section className="landing-section" id="purchase-entry">
              <div className="glass-card chart-card span-full">
                <div className="toolbar-row">
                  <div className="section-heading">
                    <div className="card-label">Purchase entry</div>
                    <h2 className="section-title">Add a purchase</h2>
                    <p className="section-copy">Log items manually or sync purchases automatically.</p>
                  </div>
                  <div className="card-copy hidden md:block max-w-xs text-right">
                    Manual is fastest. Knot keeps purchases synced in real time.
                  </div>
                </div>
                <div className="grid grid-cols-1 gap-4 md:grid-cols-[minmax(0,1.15fr)_minmax(0,0.85fr)]">
                  <ManualFoodForm onAddedAction={loadDashboard} />
                  <KnotLinkButton onLinkedAction={loadDashboard} />
                </div>
              </div>
            </section>

            <section className="kpi-strip kpi-strip--four">
              <div className="glass-card kpi-card">
                <div className="card-label">Score</div>
                <div className="card-value">
                  <AnimatedNumber value={state.dashboard.rolling.score} decimals={0} />
                </div>
                <div className="card-copy">Risk: {cnRiskFromBand(state.dashboard.rolling.risk_band)}</div>
              </div>
              <div className="glass-card kpi-card">
                <div className="card-label">Trend</div>
                <div className="card-value">{trendDelta <= 0 ? "↓" : "↑"} {Math.abs(trendDelta).toFixed(1)}</div>
                <div className="card-copy">vs 30-day baseline</div>
              </div>
              <div className="glass-card kpi-card">
                <div className="card-label">Events</div>
                <div className="card-value">{state.dashboard.events.length}</div>
                <div className="card-copy">Verified this month</div>
              </div>
              <div className="glass-card kpi-card" id="live">
                <div className="card-label">Premium</div>
                <div className="card-value">{formatCurrency(state.dashboard.premium.adjusted_cents)}</div>
                <div className="card-copy">{formatCurrency(state.dashboard.premium.credit_cents, { sign: true })} estimated adjustment</div>
              </div>
            </section>

            <section className="dashboard-main">
              <div className="dashboard-main__primary">
                <RiskGauge score={state.dashboard.rolling.score} band={state.dashboard.rolling.risk_band} />
                <div className="glass-card chart-card">
                  <div className="toolbar-row">
                    <div>
                      <div className="card-label">Score trend</div>
                      <div className="card-copy">Rolling score movement from verified purchase behavior.</div>
                    </div>
                    <div className="segmented-filter" role="tablist" aria-label="Trend range">
                      {TREND_RANGES.map((range) => (
                        <button
                          key={range.days}
                          type="button"
                          className="segmented-filter__button"
                          data-active={range.days === trendRange}
                          onClick={() => setTrendRange(range.days)}
                          aria-pressed={range.days === trendRange}
                        >
                          {range.label}
                        </button>
                      ))}
                    </div>
                  </div>
                  <TrendChart data={scoreSeries} dataKey="score" risk={cnRiskFromBand(state.dashboard.rolling.risk_band)} />
                </div>
                <ScoreExplainCard events={state.dashboard.events} />
              </div>
              <aside className="dashboard-main__secondary">
                <div className="glass-card chart-card">
                  <div className="toolbar-row">
                    <div>
                      <div className="card-label">Recent events</div>
                      <div className="card-copy">The five most recent purchase signals.</div>
                    </div>
                  </div>
                  <div className="event-feed" role="feed" aria-busy={status === "connecting"}>
                    <AnimatePresence>
                      {state.dashboard.events.slice(0, 5).map((event) => (
                        <EventCard key={event.id} event={event} />
                      ))}
                    </AnimatePresence>
                  </div>
                </div>

                {state.dashboard.knot.connected ||
                state.dashboard.knot.recent_transactions.length ? (
                  <div className="glass-card chart-card mt-4">
                    <div className="toolbar-row">
                      <div>
                        <div className="card-label">Merchant transactions</div>
                        <div className="card-copy">
                          Last 10 scored food purchases from{" "}
                          {state.dashboard.knot.merchant_name ?? "your connected merchant"}.
                        </div>
                      </div>
                    </div>
                    {state.dashboard.knot.recent_transactions.length ? (
                      <div className="event-feed event-feed--scroll" role="feed">
                        <AnimatePresence>
                          {state.dashboard.knot.recent_transactions.map((tx) => (
                            <EventCard key={tx.id} event={tx} />
                          ))}
                        </AnimatePresence>
                      </div>
                    ) : (
                      <div className="card-copy">
                        Scoring purchases now. Food items will appear here as K2 classifies them.
                      </div>
                    )}
                  </div>
                ) : null}
              </aside>
            </section>

            <section className="timeline-header" id="timeline">
              <div className="glass-card chart-card span-full">
                <div className="toolbar-row">
                  <div className="section-heading">
                    <div className="card-label">Food event history</div>
                    <h2 className="section-title section-title--compact">Purchase impact timeline</h2>
                  </div>
                  <div className="segmented-filter">
                    {FILTERS.map((item) => (
                      <button
                        key={item}
                        type="button"
                        className="segmented-filter__button"
                        data-active={item === filter}
                        onClick={() => {
                          setFilter(item);
                          setVisibleCount(6);
                        }}
                      >
                        {item}
                      </button>
                    ))}
                  </div>
                </div>
              </div>
            </section>

            <section className="timeline-list">
              {visibleEvents.map((event) => (
                <EventCard key={event.id} event={event} />
              ))}
              <div ref={sentinelRef} className="timeline-sentinel" />
            </section>
          </>
        ) : null}

        {error ? (
          <section className="landing-section">
            <div className="glass-card chart-card span-full">
              <div className="card-label">Dashboard unavailable</div>
              <div className="section-copy">{error}</div>
            </div>
          </section>
        ) : null}
      </PageTransition>
    </AppShell>
  );
}

function PatientDashboardSkeleton() {
  return (
    <>
      <section className="kpi-strip kpi-strip--four">
        {Array.from({ length: 4 }, (_, index) => (
          <div key={index} className="skeleton-card skeleton-h-sm" />
        ))}
      </section>
      <section className="dashboard-main">
        <div className="dashboard-main__primary">
          <div className="skeleton-card skeleton-h-lg" />
          <div className="skeleton-card skeleton-h-md" />
        </div>
        <div className="dashboard-main__secondary">
          <div className="skeleton-card skeleton-h-xl" />
        </div>
      </section>
    </>
  );
}
