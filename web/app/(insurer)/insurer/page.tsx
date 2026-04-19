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
  buildCohortFinancials,
  buildMemberTrend,
  cnRiskFromBand,
  CohortResponse,
  formatCompactCurrency,
  formatCurrency,
  groupBandCounts,
  InsurerMember,
  premiumDelta,
} from "@/lib/verdia";
import { emitLivePulse, emitLiveStatus } from "@/lib/realtime-events";
import { useSocket } from "@/lib/socket";
import Link from "next/link";
import { Bar, BarChart, CartesianGrid, Cell, ComposedChart, Line, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";

type InsurerState = {
  cohort: CohortResponse;
  members: InsurerMember[];
};

type DrawerPosition = {
  top: number;
  left: number;
};

type AnchorRect = {
  top: number;
  right: number;
  left: number;
  bottom: number;
  height: number;
};

export default function InsurerDashboard() {
  const { request, userId } = useApi();
  const { pushToast } = useToast();
  const [state, setState] = useState<InsurerState | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [selectedMember, setSelectedMember] = useState<InsurerMember | null>(null);
  const [drawerPosition, setDrawerPosition] = useState<DrawerPosition | null>(null);
  const [drawerAnchorRect, setDrawerAnchorRect] = useState<AnchorRect | null>(null);
  const drawerRef = useRef<HTMLElement | null>(null);
  const [heatmapColumns, setHeatmapColumns] = useState(8);

  const getDrawerPosition = useCallback((
    anchorRect: AnchorRect,
    popupSize: { width: number; height: number } = { width: 352, height: 380 },
  ): DrawerPosition => {
    const margin = 12;
    const gap = 8;
    const drawerWidth = popupSize.width;
    const estimatedDrawerHeight = popupSize.height;
    const viewportWidth = window.innerWidth;
    const viewportHeight = window.innerHeight;

    if (viewportWidth < 768) {
      const mobileTop = anchorRect.bottom + gap;
      return {
        left: margin,
        top: Math.min(
          Math.max(margin, mobileTop),
          Math.max(margin, viewportHeight - estimatedDrawerHeight - margin),
        ),
      };
    }

    const canPlaceRight = anchorRect.right + gap + drawerWidth <= viewportWidth - margin;
    const canPlaceLeft = anchorRect.left - gap - drawerWidth >= margin;

    let left = canPlaceRight
      ? anchorRect.right + gap
      : canPlaceLeft
        ? anchorRect.left - drawerWidth - gap
        : Math.max(margin, viewportWidth - drawerWidth - margin);

    let top = anchorRect.top;
    const maxTop = viewportHeight - estimatedDrawerHeight - margin;
    top = Math.min(Math.max(margin, top), Math.max(margin, maxTop));

    if (!canPlaceRight && !canPlaceLeft && viewportWidth < drawerWidth + margin * 2) {
      left = margin;
    }

    return { top, left };
  }, []);

  useLayoutEffect(() => {
    if (!selectedMember || !drawerAnchorRect || !drawerRef.current) return;
    const rect = drawerRef.current.getBoundingClientRect();
    const nextPosition = getDrawerPosition(drawerAnchorRect, {
      width: Math.ceil(rect.width),
      height: Math.ceil(rect.height),
    });
    setDrawerPosition((current) => {
      if (!current) return nextPosition;
      const sameTop = Math.abs(current.top - nextPosition.top) < 1;
      const sameLeft = Math.abs(current.left - nextPosition.left) < 1;
      return sameTop && sameLeft ? current : nextPosition;
    });
  }, [drawerAnchorRect, getDrawerPosition, selectedMember]);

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
  const financials = useMemo(
    () => (state ? buildCohortFinancials(state.cohort) : null),
    [state],
  );
  const claimsSeries = useMemo(() => {
    if (!state || !financials) return [];
    const monthlyPremium = financials.premiumRevenueCents / 12 / 100;
    const monthlyClaims = financials.projectedClaimsCents / 12 / 100;
    const monthlyBaselineClaims = financials.baselineClaimsCents / 12 / 100;
    return Array.from({ length: 6 }, (_, index) => {
      const compounding = 1 + index * 0.012;
      const claimsTrend = monthlyClaims * (1 - index * 0.01);
      const baselineTrend = monthlyBaselineClaims * compounding;
      const profit = monthlyPremium - claimsTrend;
      return {
        label: `M${index + 1}`,
        baselineClaims: Math.round(baselineTrend * 100) / 100,
        projectedClaims: Math.round(claimsTrend * 100) / 100,
        profit: Math.round(profit * 100) / 100,
        score: Math.round((state.cohort.avg_rolling_score + (2 - index) * 1.4) * 10) / 10,
      };
    });
  }, [state, financials]);

  const monthlyPremiumUsd = useMemo(
    () => (financials ? financials.premiumRevenueCents / 12 / 100 : 0),
    [financials],
  );
  const monthlyProjectedClaimsUsd = useMemo(
    () => (financials ? financials.projectedClaimsCents / 12 / 100 : 0),
    [financials],
  );
  const monthlyNetProfitUsd = useMemo(
    () => monthlyPremiumUsd - monthlyProjectedClaimsUsd,
    [monthlyPremiumUsd, monthlyProjectedClaimsUsd],
  );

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
                    <h1 className="section-title">Underwrite with live metabolic signal.</h1>
                    <p className="section-copy">
                      Track cohort risk, identify high-risk members, and monitor projected margin impact in one view.
                    </p>
                  </div>
                </div>
              </div>
            </section>

            {financials ? (
              <section className="kpi-strip kpi-strip--four">
                <div className="glass-card kpi-card">
                  <div className="card-label">Insured lives</div>
                  <div className="card-value">{state.cohort.member_count.toLocaleString()}</div>
                  <div className="card-copy">covered members</div>
                </div>
                <div className="glass-card kpi-card">
                  <div className="card-label">High risk</div>
                  <div className="card-value">{state.cohort.band_counts.diabetic.toLocaleString()}</div>
                  <div className="card-copy">{financials.highRiskShare.toFixed(1)}% of cohort</div>
                </div>
                <div className="glass-card kpi-card">
                  <div className="card-label">Annual underwriting profit</div>
                  <div className="card-value">{formatCompactCurrency(financials.netMarginCents)}</div>
                  <div className="card-copy">
                    {formatCompactCurrency(financials.perMemberMarginCents)} per member · premium − projected claims
                  </div>
                </div>
                <div className="glass-card kpi-card">
                  <div className="card-label">Loss ratio (MLR)</div>
                  <div className="card-value">{financials.lossRatioPct.toFixed(1)}%</div>
                  <div className="card-copy">
                    {financials.lossRatioDeltaPct >= 0 ? "↓" : "↑"}{" "}
                    {Math.abs(financials.lossRatioDeltaPct).toFixed(1)}pp vs A1C baseline
                  </div>
                </div>
              </section>
            ) : null}

            <section className="dashboard-main">
              <div className="dashboard-main__primary">
                <div className="glass-card heatmap-card cohort-risk-card">
                  <div className="toolbar-row">
                    <div className="cohort-risk-card__heading">
                      <div className="card-label">Cohort risk distribution</div>
                      <div className="card-copy">Member grid colored by current rolling risk.</div>
                    </div>
                  </div>
                  <CohortHeatmap
                    members={state.members.slice(0, 64)}
                    columns={heatmapColumns}
                    onSelect={(member, anchorRect) => {
                      setSelectedMember(member);
                      if (!anchorRect) {
                        setDrawerAnchorRect(null);
                        setDrawerPosition(null);
                        return;
                      }
                      const nextAnchor = {
                        top: anchorRect.top,
                        right: anchorRect.right,
                        left: anchorRect.left,
                        bottom: anchorRect.bottom,
                        height: anchorRect.height,
                      };
                      setDrawerAnchorRect(nextAnchor);
                      setDrawerPosition(getDrawerPosition(nextAnchor));
                    }}
                  />
                  <div className="cohort-risk-card__band">
                    <div className="card-label">Risk band distribution</div>
                    <div className="chart-shell chart-shell--band">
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
                </div>
              </div>

              <aside className="dashboard-main__secondary">
                <div className="glass-card chart-card members-card" id="members">
                  <div className="card-label">Top 5 highest-risk members</div>
                  <div className="member-list">
                    {topMembers.map((member) => (
                      <button
                        key={member.id}
                        type="button"
                        className="member-row text-left"
                        onClick={(event) => {
                          setSelectedMember(member);
                          const rect = event.currentTarget.getBoundingClientRect();
                          const nextAnchor = {
                            top: rect.top,
                            right: rect.right,
                            left: rect.left,
                            bottom: rect.bottom,
                            height: rect.height,
                          };
                          setDrawerAnchorRect(nextAnchor);
                          setDrawerPosition(getDrawerPosition(nextAnchor));
                        }}
                      >
                        <div className="member-row__identity">
                          <div className="member-row__title font-medium text-ink">{member.email || `member-${member.id}`}</div>
                          <div className="card-copy">Member {member.id}</div>
                        </div>
                        <div className="card-copy member-row__value">Score {(member.rolling_score ?? 0).toFixed(1)}</div>
                        <div className="member-row__badge">
                          <RiskBadge level={cnRiskFromBand(member.risk_band)} />
                        </div>
                        <div className="h-16 member-row__chart">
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
                    <div className="card-label">Monthly financial outlook</div>
                    <div className="card-copy">
                      Bars show monthly claims (baseline vs projected). The line shows monthly net underwriting
                      profit, calculated as premium minus projected claims.
                    </div>
                  </div>
                  {financials ? (
                    <div className="insurer-summary-metrics">
                      <div>
                        <div className="card-label">Monthly premium</div>
                        <div className="card-value text-lg">
                          {`$${Math.round(monthlyPremiumUsd).toLocaleString()}`}
                        </div>
                      </div>
                      <div>
                        <div className="card-label">Monthly projected claims</div>
                        <div className="card-value text-lg">
                          {`$${Math.round(monthlyProjectedClaimsUsd).toLocaleString()}`}
                        </div>
                      </div>
                      <div>
                        <div className="card-label">Monthly net profit</div>
                        <div className="card-value text-lg">
                          {`${monthlyNetProfitUsd < 0 ? "-" : ""}$${Math.round(Math.abs(monthlyNetProfitUsd)).toLocaleString()}`}
                        </div>
                      </div>
                    </div>
                  ) : null}
                </div>
                <div className="card-copy flex flex-wrap gap-4">
                  <span className="inline-flex items-center gap-2">
                    <span className="inline-block h-2 w-2 rounded-full bg-[rgba(79,70,229,0.6)]" />
                    Baseline claims
                  </span>
                  <span className="inline-flex items-center gap-2">
                    <span className="inline-block h-2 w-2 rounded-full bg-[rgba(29,158,117,0.75)]" />
                    Projected claims
                  </span>
                  <span className="inline-flex items-center gap-2">
                    <span className="inline-block h-2 w-2 rounded-full bg-[var(--risk-low)]" />
                    Net profit
                  </span>
                </div>
                <div className="chart-shell">
                  <ResponsiveContainer width="100%" height="100%">
                    <ComposedChart data={claimsSeries}>
                      <CartesianGrid stroke="rgba(15, 23, 42, 0.08)" vertical={false} />
                      <XAxis dataKey="label" axisLine={false} tickLine={false} tick={{ fill: "var(--color-ink-muted)" }} />
                      <YAxis
                        yAxisId="left"
                        axisLine={false}
                        tickLine={false}
                        tick={{ fill: "var(--color-ink-muted)" }}
                        tickFormatter={(value: number) => `$${Math.round(value / 1000)}K`}
                      />
                      <YAxis
                        yAxisId="right"
                        orientation="right"
                        axisLine={false}
                        tickLine={false}
                        tick={{ fill: "var(--color-ink-muted)" }}
                      />
                      <Tooltip
                        contentStyle={{
                          borderRadius: 8,
                          background: "rgba(255,255,255,0.94)",
                          border: "1px solid rgba(15,23,42,0.08)",
                        }}
                        formatter={(value: number, name: string) =>
                          name === "score"
                            ? [value.toFixed(1), "Avg score"]
                            : [
                                `$${value.toLocaleString(undefined, { maximumFractionDigits: 0 })}`,
                                name === "profit"
                                  ? "Net profit"
                                  : name === "projectedClaims"
                                    ? "Projected claims"
                                    : "Baseline claims",
                              ]
                        }
                      />
                      <Bar
                        yAxisId="left"
                        dataKey="baselineClaims"
                        name="baselineClaims"
                        fill="rgba(79, 70, 229, 0.22)"
                        radius={[8, 8, 0, 0]}
                      />
                      <Bar
                        yAxisId="left"
                        dataKey="projectedClaims"
                        name="projectedClaims"
                        fill="rgba(29, 158, 117, 0.45)"
                        radius={[8, 8, 0, 0]}
                      />
                      <Line
                        yAxisId="left"
                        type="monotone"
                        dataKey="profit"
                        name="profit"
                        stroke="var(--risk-low)"
                        strokeWidth={2.75}
                        dot={{ r: 3, strokeWidth: 0, fill: "var(--risk-low)" }}
                      />
                      <Line
                        yAxisId="right"
                        type="monotone"
                        dataKey="score"
                        name="score"
                        stroke="var(--accent-primary)"
                        strokeWidth={2}
                        strokeDasharray="4 3"
                        dot={false}
                      />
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

        {selectedMember ? (
          <>
            <button
              type="button"
              className="drawer-backdrop"
              onClick={() => {
                setSelectedMember(null);
                setDrawerPosition(null);
                setDrawerAnchorRect(null);
              }}
            />
            <aside
              ref={drawerRef}
              className="glass-card member-drawer"
              style={
                drawerPosition
                  ? { top: `${drawerPosition.top}px`, left: `${drawerPosition.left}px`, right: "auto" }
                  : undefined
              }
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
            </aside>
          </>
        ) : null}
      </PageTransition>
    </AppShell>
  );
}

function InsurerSkeleton() {
  return (
    <>
      <section className="kpi-strip kpi-strip--four">
        {Array.from({ length: 4 }, (_, index) => (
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
