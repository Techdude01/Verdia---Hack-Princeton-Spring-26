"use client";

import { useEffect, useMemo, useState } from "react";
import { ArrowLeftRight } from "lucide-react";

import { AppShell } from "@/components/layout/app-shell";
import { PageTransition } from "@/components/layout/page-transition";
import { StructuralButton } from "@/components/ui/structural-button";
import { TrendChart } from "@/components/ui/trend-chart";
import { useApi } from "@/lib/api";
import { formatCurrency, PatientTrendResponse, toChartSeries, toPremiumSeries } from "@/lib/verdia";

export default function TrendsPage() {
  const { request } = useApi();
  const [data, setData] = useState<PatientTrendResponse | null>(null);

  useEffect(() => {
    request<PatientTrendResponse>("/patient/trends?days=30").then(setData).catch(console.error);
  }, [request]);

  const scoreSeries = useMemo(() => toChartSeries(data?.scores ?? []), [data]);
  const premiumSeries = useMemo(() => toPremiumSeries(data?.premiums ?? []), [data]);

  return (
    <AppShell role="patient">
      <PageTransition>
        <section className="landing-section">
          <div className="glass-card chart-card span-full">
            <div className="toolbar-row">
              <div className="section-heading">
                <div className="card-label">30-day trends</div>
                <h1 className="section-title">Score movement and premium alignment.</h1>
                <p className="section-copy">
                  Compare metabolic score movement against pricing changes over the last month.
                </p>
              </div>
              <StructuralButton href="/dashboard" variant="secondary">
                Back to overview
              </StructuralButton>
            </div>
          </div>
        </section>

        {!data ? (
          <section className="landing-section">
            <div className="skeleton-card span-full skeleton-h-md" />
            <div className="skeleton-card span-full skeleton-h-md" />
          </section>
        ) : (
          <>
            <section className="landing-section">
              <div className="glass-card chart-card span-full">
                <div className="toolbar-row">
                  <div>
                    <div className="card-label">Rolling score</div>
                    <div className="card-copy">0 is best, 100 is highest metabolic risk.</div>
                  </div>
                  <ArrowLeftRight size={16} className="text-ink-muted" />
                </div>
                <TrendChart data={scoreSeries} dataKey="score" risk="medium" />
              </div>
            </section>

            <section className="landing-section">
              <div className="glass-card chart-card span-full">
                <div className="toolbar-row">
                  <div>
                    <div className="card-label">Adjusted premium</div>
                    <div className="card-copy">
                      Latest premium {premiumSeries.length ? formatCurrency(Math.round(premiumSeries[premiumSeries.length - 1].premium * 100)) : "$0.00"}
                    </div>
                  </div>
                </div>
                <TrendChart data={premiumSeries} dataKey="premium" risk="low" />
              </div>
            </section>
          </>
        )}
      </PageTransition>
    </AppShell>
  );
}
