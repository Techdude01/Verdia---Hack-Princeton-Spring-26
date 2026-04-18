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

const FILTERS = ["All", "High Impact", "Low Impact", "Recent"] as const;

export default function PatientDashboard() {
  const { request } = useApi();
  const { pushToast } = useToast();
  const [state, setState] = useState<DashboardState | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [filter, setFilter] = useState<(typeof FILTERS)[number]>("All");
  const [visibleCount, setVisibleCount] = useState(6);
  const [loadingMore, setLoadingMore] = useState(false);
  const sentinelRef = useRef<HTMLDivElement | null>(null);

  const loadDashboard = useCallback(async () => {
    try {
      const [dashboard, trends] = await Promise.all([
        request<PatientDashboardResponse>("/patient/dashboard"),
        request<PatientTrendResponse>("/patient/trends?days=30"),
      ]);
      const nextState = { dashboard, trends };
      setState(nextState);
      setError(null);
      return nextState;
    } catch (nextError: unknown) {
      setError(nextError instanceof Error ? nextError.message : "Failed to load dashboard");
      return null;
    }
  }, [request]);

  useEffect(() => {
    void loadDashboard();
  }, [loadDashboard]);

  const handleLiveRefresh = useCallback(async () => {
    const nextState = await loadDashboard();
    emitLivePulse();
    if (!nextState) return;
    pushToast({
      title: "Score update",
      description: `Rolling score refreshed to ${nextState.dashboard.rolling.score.toFixed(0)}.`,
      tone: cnRiskFromBand(nextState.dashboard.rolling.risk_band),
    });
  }, [loadDashboard, pushToast]);

  const { socket, status } = useSocket(
    state ? { user_id: state.dashboard.user.id, role: "patient" } : null,
  );

  useEffect(() => {
    emitLiveStatus(status);
  }, [status]);

  useEffect(() => {
    if (!socket) return;
    const onScoreUpdate = () => {
      void handleLiveRefresh();
    };
    socket.on("score_update", onScoreUpdate);
    return () => {
      socket.off("score_update", onScoreUpdate);
    };
  }, [handleLiveRefresh, socket]);

  const scoreSeries = useMemo(() => toChartSeries(state?.trends.scores ?? []), [state]);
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
      if (!entries[0]?.isIntersecting || loadingMore) return;
      setLoadingMore(true);
      window.setTimeout(() => {
        setVisibleCount((current) => current + 4);
        setLoadingMore(false);
      }, 420);
    });
    observer.observe(target);
    return () => observer.disconnect();
  }, [loadingMore]);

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
                  <KnotLinkButton />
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
                      <div className="card-label">7-day score trend</div>
                      <div className="card-copy">Rolling score movement from verified purchase behavior.</div>
                    </div>
                    <div className="card-copy">30D window</div>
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
              </aside>
            </section>

            <section className="timeline-header" id="timeline">
              <div className="glass-card chart-card span-full">
                <div className="toolbar-row">
                  <div className="section-heading">
                    <div className="card-label">Food event history</div>
                    <h2 className="section-title">Purchase impact timeline</h2>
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
              {loadingMore ? <TimelineSkeleton /> : null}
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

function TimelineSkeleton() {
  return (
    <div className="event-feed">
      {Array.from({ length: 2 }, (_, index) => (
        <div key={index} className="skeleton-card" style={{ height: "9rem" }} />
      ))}
    </div>
  );
}
