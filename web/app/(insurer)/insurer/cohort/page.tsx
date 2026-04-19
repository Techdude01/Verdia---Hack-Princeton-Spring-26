"use client";

import { AppShell } from "@/components/layout/app-shell";
import { PageTransition } from "@/components/layout/page-transition";
import { AnimatedNumber } from "@/components/ui/animated-number";
import { CohortHeatmap } from "@/components/ui/cohort-heatmap";
import { InsurerAccessPanel } from "@/components/ui/insurer-access-panel";
import { useApi } from "@/lib/api";
import {
  buildCohortFinancials,
  CohortResponse,
  formatCompactCurrency,
  groupBandCounts,
  InsurerMember,
} from "@/lib/verdia";
import { useEffect, useMemo, useState } from "react";
import { Bar, BarChart, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

export default function InsurerCohortPage() {
  const { request } = useApi();
  const [cohort, setCohort] = useState<CohortResponse | null>(null);
  const [members, setMembers] = useState<InsurerMember[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [heatmapColumns, setHeatmapColumns] = useState(8);

  useEffect(() => {
    request<CohortResponse>("/insurer/cohort")
      .then((response) => {
        setCohort(response);
        setError(null);
      })
      .catch((nextError) => {
        setCohort(null);
        setError(nextError instanceof Error ? nextError.message : "Unable to load cohort.");
      });
  }, [request]);

  useEffect(() => {
    request<{ items: InsurerMember[] }>("/insurer/members")
      .then((response) => {
        setMembers(response.items);
      })
      .catch(() => {
        setMembers([]);
      });
  }, [request]);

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

  const distribution = useMemo(() => groupBandCounts(members), [members]);
  const financials = useMemo(() => (cohort ? buildCohortFinancials(cohort) : null), [cohort]);

  return (
    <AppShell role="insurer">
      <PageTransition>
        {error ? (
          <InsurerAccessPanel
            title="This account cannot open the cohort view."
            error={error}
          />
        ) : null}

        {cohort ? (
          <>
            <section className="landing-section">
              <div className="glass-card chart-card span-full">
                <div className="section-heading">
                  <div className="card-label">Insurer cohort command</div>
                  <h1 className="section-title">Underwrite with metabolic signal, not lagging claims alone.</h1>
                  <p className="section-copy">
                    Monitor live cohort risk, spot members moving into higher-risk bands, and translate behavior change into premium projections.
                  </p>
                </div>
              </div>
            </section>

            {financials ? (
              <section className="kpi-strip kpi-strip--five">
                <div className="glass-card kpi-card">
                  <div className="card-label">Insured lives</div>
                  <div className="card-value">{cohort.member_count.toLocaleString()}</div>
                  <div className="card-copy">covered members</div>
                </div>
                <div className="glass-card kpi-card">
                  <div className="card-label">Avg metabolic score</div>
                  <div className="card-value">
                    <AnimatedNumber value={cohort.avg_rolling_score} decimals={1} />
                  </div>
                  <div className="card-copy">
                    {financials.scoreDeltaVsNeutral <= 0 ? "↓" : "↑"}{" "}
                    {Math.abs(financials.scoreDeltaVsNeutral).toFixed(1)} vs neutral 50
                  </div>
                </div>
                <div className="glass-card kpi-card">
                  <div className="card-label">High risk</div>
                  <div className="card-value">{cohort.band_counts.diabetic.toLocaleString()}</div>
                  <div className="card-copy">{financials.highRiskShare.toFixed(1)}% of cohort</div>
                </div>
                <div className="glass-card kpi-card">
                  <div className="card-label">Annual underwriting profit</div>
                  <div className="card-value">{formatCompactCurrency(financials.netMarginCents)}</div>
                  <div className="card-copy">
                    {formatCompactCurrency(financials.perMemberMarginCents)} per member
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
                <div className="glass-card heatmap-card">
                  <div className="toolbar-row">
                    <div>
                      <div className="card-label">Cohort risk distribution</div>
                      <div className="card-copy">Live view of members colored by current rolling risk.</div>
                    </div>
                  </div>
                  <CohortHeatmap members={members.slice(0, 64)} columns={heatmapColumns} onSelect={() => {}} />
                </div>
              </div>

              <aside className="dashboard-main__secondary">
                <div className="glass-card chart-card">
                  <div className="card-label">Risk band distribution</div>
                  <div className="chart-shell">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart
                        data={[
                          { name: "Low", value: distribution.low },
                          { name: "Medium", value: distribution.medium },
                          { name: "High", value: distribution.high },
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
              </aside>
            </section>
          </>
        ) : null}
      </PageTransition>
    </AppShell>
  );
}
