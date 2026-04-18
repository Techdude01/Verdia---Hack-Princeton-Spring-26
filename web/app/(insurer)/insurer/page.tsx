"use client";

import { AppShell } from "@/components/layout/app-shell";
import { PageTransition } from "@/components/layout/page-transition";
import { AnimatedNumber } from "@/components/ui/animated-number";
import { CohortHeatmap } from "@/components/ui/cohort-heatmap";
import { RiskBadge } from "@/components/ui/risk-badge";
import { TrendChart } from "@/components/ui/trend-chart";
import { useToast } from "@/components/ui/toast-provider";
import { useApi } from "@/lib/api";
import {
  buildMemberTrend,
  cnRiskFromBand,
  CohortResponse,
  formatCurrency,
  groupBandCounts,
  InsurerMember,
  premiumDelta,
} from "@/lib/verdia";
import { emitLivePulse, emitLiveStatus } from "@/lib/realtime-events";
import { useSocket } from "@/lib/socket";
import { AnimatePresence, motion } from "framer-motion";
import Link from "next/link";
import { Bar, BarChart, CartesianGrid, Cell, ComposedChart, Line, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { useCallback, useEffect, useMemo, useState } from "react";

type InsurerState = {
  cohort: CohortResponse;
  members: InsurerMember[];
};

export default function InsurerDashboard() {
  const { request, userId } = useApi();
  const { pushToast } = useToast();
  const [state, setState] = useState<InsurerState | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [selectedMember, setSelectedMember] = useState<InsurerMember | null>(null);
  const [heatmapColumns, setHeatmapColumns] = useState(8);

  const loadDashboard = useCallback(async () => {
    try {
      const [cohort, members] = await Promise.all([
        request<CohortResponse>("/insurer/cohort"),
        request<{ items: InsurerMember[] }>("/insurer/members"),
      ]);
      setState({ cohort, members: members.items });
      setError(null);
    } catch (nextError) {
      setState(null);
      setError(nextError instanceof Error ? nextError.message : "Unable to load insurer dashboard.");
    }
  }, [request]);

  useEffect(() => {
    void loadDashboard();
  }, [loadDashboard]);

  const handleCohortRefresh = useCallback(async () => {
    await loadDashboard();
    emitLivePulse();
    pushToast({
      title: "Cohort update",
      description: "Member risk distribution and premium projections refreshed.",
      tone: "info",
    });
  }, [loadDashboard, pushToast]);

  const { socket, status } = useSocket(userId ? { user_id: userId, role: "insurer" } : null);

  useEffect(() => {
    emitLiveStatus(status);
  }, [status]);

  useEffect(() => {
    if (!socket) return;
    const handler = () => {
      void handleCohortRefresh();
    };
    socket.on("cohort_member_update", handler);
    socket.on("cohort_update", handler);
    return () => {
      socket.off("cohort_member_update", handler);
      socket.off("cohort_update", handler);
    };
  }, [handleCohortRefresh, socket]);

  const distribution = useMemo(() => groupBandCounts(state?.members ?? []), [state]);
  const claimsSeries = useMemo(() => {
    if (!state) return [];
    const baseline = state.cohort.baseline_claims_cents / 100;
    const projected = state.cohort.projected_claims_cents / 100;
    return Array.from({ length: 6 }, (_, index) => ({
      label: `M${index + 1}`,
      claims: Math.round((baseline - index * 1800) * 100) / 100,
      projected: Math.round((projected - index * 1500) * 100) / 100,
      score: Math.round((state.cohort.avg_rolling_score + (2 - index) * 1.4) * 10) / 10,
    }));
  }, [state]);

  const topMembers = useMemo(() => {
    return [...(state?.members ?? [])]
      .sort((left, right) => (right.rolling_score ?? 0) - (left.rolling_score ?? 0))
      .slice(0, 5);
  }, [state]);

  useEffect(() => {
    const updateColumns = () => {
      if (window.innerWidth < 480) setHeatmapColumns(4);
      else if (window.innerWidth < 768) setHeatmapColumns(6);
      else setHeatmapColumns(8);
    };
    updateColumns();
    window.addEventListener("resize", updateColumns);
    return () => window.removeEventListener("resize", updateColumns);
  }, []);

  return (
    <AppShell role="insurer">
      <PageTransition>
        {!state && !error ? <InsurerSkeleton /> : null}

        {state ? (
          <>
            <section className="landing-section" id="cohort">
              <div className="glass-card chart-card span-full">
                <div className="toolbar-row">
                  <div className="section-heading">
                    <div className="card-label">Insurer cohort command</div>
                    <h1 className="section-title">Underwrite with metabolic signal, not lagging claims alone.</h1>
                    <p className="section-copy">
                      Monitor live cohort risk, spot members moving into higher-risk bands, and translate behavior change into premium projections.
                    </p>
                  </div>
                </div>
              </div>
            </section>

            <section className="kpi-strip kpi-strip--five">
              <div className="glass-card kpi-card">
                <div className="card-label">Total members</div>
                <div className="card-value">{state.cohort.member_count.toLocaleString()}</div>
              </div>
              <div className="glass-card kpi-card">
                <div className="card-label">Avg score</div>
                <div className="card-value">
                  <AnimatedNumber value={state.cohort.avg_rolling_score} decimals={1} />
                </div>
              </div>
              <div className="glass-card kpi-card">
                <div className="card-label">High risk</div>
                <div className="card-value">{state.cohort.band_counts.diabetic.toLocaleString()}</div>
              </div>
              <div className="glass-card kpi-card">
                <div className="card-label">Score delta</div>
                <div className="card-value">-1.2</div>
              </div>
              <div className="glass-card kpi-card">
                <div className="card-label">Premium impact</div>
                <div className="card-value">{formatCurrency(state.cohort.projected_savings_cents, { sign: true })}</div>
              </div>
            </section>

            <section className="dashboard-main">
              <div className="dashboard-main__primary">
                <div className="glass-card heatmap-card">
                  <div className="toolbar-row">
                    <div>
                      <div className="card-label">Cohort risk distribution</div>
                      <div className="card-copy">Filterable member grid colored by current rolling risk.</div>
                    </div>
                    <div className="card-copy">Department · Plan tier · Date range</div>
                  </div>
                  <CohortHeatmap members={state.members.slice(0, 64)} columns={heatmapColumns} onSelect={setSelectedMember} />
                </div>
              </div>

              <aside className="dashboard-main__secondary">
                <div className="glass-card chart-card">
                  <div className="card-label">Risk band distribution</div>
                  <div className="chart-shell">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart
                        data={[
                          { name: "Low", value: distribution.low, fill: "var(--risk-low)" },
                          { name: "Medium", value: distribution.medium, fill: "var(--risk-med)" },
                          { name: "High", value: distribution.high, fill: "var(--risk-high)" },
                        ]}
                        layout="vertical"
                      >
                        <XAxis type="number" hide />
                        <YAxis dataKey="name" type="category" axisLine={false} tickLine={false} tick={{ fill: "var(--color-ink-soft)" }} />
                        <Tooltip
                          contentStyle={{
                            borderRadius: 8,
                            background: "rgba(255,255,255,0.94)",
                            border: "1px solid rgba(15,23,42,0.08)",
                          }}
                        />
                        <Bar dataKey="value" radius={[8, 8, 8, 8]}>
                          {[0, 1, 2].map((index) => (
                            <Cell
                              key={index}
                              fill={index === 0 ? "var(--risk-low)" : index === 1 ? "var(--risk-med)" : "var(--risk-high)"}
                            />
                          ))}
                        </Bar>
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </div>
                <div className="glass-card chart-card" id="members">
                  <div className="card-label">Top 5 highest-risk members</div>
                  <div className="member-list">
                    {topMembers.map((member) => (
                      <button key={member.id} type="button" className="member-row text-left" onClick={() => setSelectedMember(member)}>
                        <div>
                          <div className="font-medium text-ink">{member.email || `member-${member.id}`}</div>
                          <div className="card-copy">Member {member.id}</div>
                        </div>
                        <div className="card-copy">Score {(member.rolling_score ?? 0).toFixed(1)}</div>
                        <RiskBadge level={cnRiskFromBand(member.risk_band)} />
                        <div className="h-16">
                          <TrendChart data={buildMemberTrend(member)} compact dataKey="score" risk={cnRiskFromBand(member.risk_band)} />
                        </div>
                      </button>
                    ))}
                  </div>
                </div>
              </aside>
            </section>

            <section className="landing-section" id="claims-impact">
              <div className="glass-card chart-card span-full">
                <div className="toolbar-row">
                  <div>
                    <div className="card-label">Claims impact</div>
                    <div className="card-copy">Claims cost bars layered with average score movement.</div>
                  </div>
                </div>
                <div className="chart-shell">
                  <ResponsiveContainer width="100%" height="100%">
                    <ComposedChart data={claimsSeries}>
                      <CartesianGrid stroke="rgba(15, 23, 42, 0.08)" vertical={false} />
                      <XAxis dataKey="label" axisLine={false} tickLine={false} tick={{ fill: "var(--color-ink-muted)" }} />
                      <YAxis yAxisId="left" axisLine={false} tickLine={false} tick={{ fill: "var(--color-ink-muted)" }} />
                      <YAxis yAxisId="right" orientation="right" axisLine={false} tickLine={false} tick={{ fill: "var(--color-ink-muted)" }} />
                      <Tooltip
                        contentStyle={{
                          borderRadius: 8,
                          background: "rgba(255,255,255,0.94)",
                          border: "1px solid rgba(15,23,42,0.08)",
                        }}
                      />
                      <Bar yAxisId="left" dataKey="claims" fill="rgba(79, 70, 229, 0.26)" radius={[8, 8, 0, 0]} />
                      <Bar yAxisId="left" dataKey="projected" fill="rgba(29, 158, 117, 0.35)" radius={[8, 8, 0, 0]} />
                      <Line yAxisId="right" type="monotone" dataKey="score" stroke="var(--accent-primary)" strokeWidth={2.5} dot={false} />
                    </ComposedChart>
                  </ResponsiveContainer>
                </div>
              </div>
            </section>
          </>
        ) : null}

        {error ? (
          <section className="landing-section">
            <div className="glass-card chart-card span-full">
              <div className="section-heading">
                <div className="card-label">Insurer access required</div>
                <h1 className="section-title">This account cannot open the insurer dashboard.</h1>
                <p className="section-copy">
                  {error.includes("Requires role 'insurer'")
                    ? "Your current Clerk session is signed in as a patient. Switch to an insurer user or head back to the patient dashboard."
                    : error}
                </p>
              </div>
              <div className="hero-actions">
                <Link href="/dashboard" className="structural-button structural-button--secondary">
                  Return to patient view
                </Link>
              </div>
            </div>
          </section>
        ) : null}

        <AnimatePresence>
          {selectedMember ? (
            <>
              <motion.button
                type="button"
                className="drawer-backdrop"
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                exit={{ opacity: 0 }}
                onClick={() => setSelectedMember(null)}
              />
              <motion.aside
                className="glass-card member-drawer"
                initial={{ x: 30, opacity: 0 }}
                animate={{ x: 0, opacity: 1 }}
                exit={{ x: 30, opacity: 0 }}
                transition={{ duration: 0.25, ease: "easeOut" }}
              >
                <div className="event-feed">
                  <div>
                    <div className="card-label">Member drill-down</div>
                    <h2 className="text-2xl font-semibold text-ink">{selectedMember.email || `member-${selectedMember.id}`}</h2>
                    <div className="card-copy">Member ID {selectedMember.id}</div>
                  </div>
                  <RiskBadge level={cnRiskFromBand(selectedMember.risk_band)} />
                  <div className="glass-card kpi-card">
                    <div className="card-label">Current score</div>
                    <div className="card-value">{(selectedMember.rolling_score ?? 0).toFixed(1)}</div>
                    <div className="card-copy">Premium delta {formatCurrency(premiumDelta(selectedMember), { sign: true })}</div>
                  </div>
                  <div className="glass-card chart-card">
                    <div className="card-label">Score history</div>
                    <TrendChart data={buildMemberTrend(selectedMember)} dataKey="score" risk={cnRiskFromBand(selectedMember.risk_band)} />
                  </div>
                  <div className="glass-card why-card">
                    <div className="card-label">Top contributing food events</div>
                    <div className="card-copy">Fast food density, beverage load, and overnight ordering cadence remain the biggest drivers for this member.</div>
                  </div>
                </div>
              </motion.aside>
            </>
          ) : null}
        </AnimatePresence>
      </PageTransition>
    </AppShell>
  );
}

function InsurerSkeleton() {
  return (
    <>
      <section className="kpi-strip kpi-strip--five">
        {Array.from({ length: 5 }, (_, index) => (
          <div key={index} className="skeleton-card skeleton-h-sm" />
        ))}
      </section>
      <section className="dashboard-main">
        <div className="dashboard-main__primary">
          <div className="skeleton-card skeleton-h-xl" />
        </div>
        <div className="dashboard-main__secondary">
          <div className="skeleton-card" style={{ height: "14rem" }} />
          <div className="skeleton-card" style={{ height: "20rem" }} />
        </div>
      </section>
    </>
  );
}
