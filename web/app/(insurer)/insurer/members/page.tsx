"use client";

import { AppShell } from "@/components/layout/app-shell";
import { PageTransition } from "@/components/layout/page-transition";
import { AnimatedNumber } from "@/components/ui/animated-number";
import { RiskBadge } from "@/components/ui/risk-badge";
import { InsurerAccessPanel } from "@/components/ui/insurer-access-panel";
import { TrendChart } from "@/components/ui/trend-chart";
import { useApi } from "@/lib/api";
import {
  buildMemberTrend,
  cnRiskFromBand,
  formatCurrency,
  groupBandCounts,
  InsurerMember,
  premiumDelta,
} from "@/lib/verdia";
import { useEffect, useMemo, useState } from "react";

export default function InsurerMembersPage() {
  const { request } = useApi();
  const [members, setMembers] = useState<InsurerMember[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [query, setQuery] = useState("");
  const [selectedMember, setSelectedMember] = useState<InsurerMember | null>(null);

  useEffect(() => {
    setIsLoading(true);
    request<{ items: InsurerMember[] }>("/insurer/members")
      .then((response) => {
        setMembers(response.items);
        setSelectedMember((current) => current ?? response.items[0] ?? null);
        setError(null);
      })
      .catch((nextError) => {
        setMembers([]);
        setSelectedMember(null);
        setError(nextError instanceof Error ? nextError.message : "Unable to load members.");
      })
      .finally(() => {
        setIsLoading(false);
      });
  }, [request]);

  const sortedMembers = useMemo(() => {
    return [...members].sort((left, right) => (right.rolling_score ?? 0) - (left.rolling_score ?? 0));
  }, [members]);

  const filteredMembers = useMemo(() => {
    const cleaned = query.trim().toLowerCase();
    if (!cleaned) return sortedMembers;
    return sortedMembers.filter((member) => {
      const email = (member.email || "").toLowerCase();
      const id = String(member.id);
      return email.includes(cleaned) || id.includes(cleaned);
    });
  }, [query, sortedMembers]);

  const distribution = useMemo(() => groupBandCounts(members), [members]);
  const avgScore = useMemo(() => {
    if (!members.length) return 0;
    const total = members.reduce((acc, member) => acc + (member.rolling_score ?? 0), 0);
    return total / members.length;
  }, [members]);

  const selected = selectedMember && filteredMembers.some((member) => member.id === selectedMember.id)
    ? selectedMember
    : filteredMembers[0] ?? null;

  return (
    <AppShell role="insurer">
      <PageTransition>
        <section className="landing-section">
          <div className="glass-card chart-card span-full">
            <div className="section-heading">
              <div className="card-label">Member roster</div>
              <h1 className="section-title">Track the members driving the cohort trendline.</h1>
              <p className="section-copy">
                Review current rolling scores, premium deltas, and mini trendlines for each member in the insurer cohort.
              </p>
            </div>
          </div>
        </section>

        {error ? (
          <InsurerAccessPanel
            title="This account cannot open the members view."
            error={error}
          />
        ) : isLoading ? (
          <>
            <section className="kpi-strip kpi-strip--four">
              {Array.from({ length: 4 }).map((_, index) => (
                <div key={index} className="glass-card kpi-card">
                  <div className="card-label">Loading</div>
                  <div className="card-value">—</div>
                </div>
              ))}
            </section>

            <section className="landing-section">
              <div className="grid gap-4 lg:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]">
                <div className="glass-card claims-card">
                  <div className="card-label">Member list</div>
                  <div className="card-copy">Loading members...</div>
                </div>
                <aside className="glass-card chart-card">
                  <div className="card-label">Selected member</div>
                  <div className="card-copy">Loading member details...</div>
                </aside>
              </div>
            </section>
          </>
        ) : (
          <>
            <section className="kpi-strip kpi-strip--four">
              <div className="glass-card kpi-card">
                <div className="card-label">Members</div>
                <div className="card-value">{members.length.toLocaleString()}</div>
              </div>
              <div className="glass-card kpi-card">
                <div className="card-label">Avg score</div>
                <div className="card-value">
                  <AnimatedNumber value={avgScore} decimals={1} />
                </div>
              </div>
              <div className="glass-card kpi-card">
                <div className="card-label">High risk</div>
                <div className="card-value">{distribution.high.toLocaleString()}</div>
              </div>
              <div className="glass-card kpi-card">
                <div className="card-label">Medium risk</div>
                <div className="card-value">{distribution.medium.toLocaleString()}</div>
              </div>
            </section>

            <section className="landing-section">
              <div className="dashboard-main">
                <div className="dashboard-main__primary">
                  <div className="glass-card claims-card">
                  <div className="toolbar-row">
                    <div>
                      <div className="card-label">Member list</div>
                      <div className="card-copy">Search by email or member ID.</div>
                    </div>
                    <input
                      value={query}
                      onChange={(event) => setQuery(event.target.value)}
                      placeholder="Search members..."
                      className="w-full sm:w-72 rounded-md border border-outline bg-surface px-3 py-2 text-sm text-ink placeholder:text-ink-soft"
                    />
                  </div>
                  <div className="claims-list">
                    {filteredMembers.map((member) => (
                      <button
                        key={member.id}
                        type="button"
                        className="surface-card claims-row text-left"
                        onClick={() => setSelectedMember(member)}
                      >
                        <div className="flex min-w-0 items-center justify-between gap-3">
                          <div className="min-w-0">
                            <div className="font-medium text-ink truncate">{member.email || `member-${member.id}`}</div>
                            <div className="card-copy">
                              ID {member.id} · Score {(member.rolling_score ?? 0).toFixed(1)} · Delta{" "}
                              {formatCurrency(premiumDelta(member), { sign: true })}
                            </div>
                          </div>
                          <RiskBadge level={cnRiskFromBand(member.risk_band)} />
                        </div>
                      </button>
                    ))}
                    {!filteredMembers.length ? (
                      <div className="card-copy">No members match your search.</div>
                    ) : null}
                  </div>
                </div>
                </div>

                <aside className="dashboard-main__secondary">
                  <div className="glass-card chart-card">
                  <div className="card-label">Selected member</div>
                  {selected ? (
                    <div className="panel-stack">
                      <div>
                        <div className="font-medium text-ink">{selected.email || `member-${selected.id}`}</div>
                        <div className="card-copy">Member ID {selected.id}</div>
                      </div>
                      <div className="hero-stat">
                        <div className="card-label">Rolling score</div>
                        <div className="section-title">{(selected.rolling_score ?? 0).toFixed(1)}</div>
                        <RiskBadge level={cnRiskFromBand(selected.risk_band)} />
                      </div>
                      <div className="hero-stat">
                        <div className="card-label">Baseline premium</div>
                        <div className="font-medium text-ink">{formatCurrency(selected.baseline_premium_cents)}</div>
                        <div className="card-copy">
                          Adjusted {formatCurrency(selected.adjusted_premium_cents)} · Delta{" "}
                          {formatCurrency(premiumDelta(selected), { sign: true })}
                        </div>
                      </div>
                      <div className="h-40">
                        <TrendChart
                          data={buildMemberTrend(selected)}
                          compact
                          dataKey="score"
                          risk={cnRiskFromBand(selected.risk_band)}
                        />
                      </div>
                    </div>
                  ) : (
                    <div className="card-copy">Select a member to inspect details.</div>
                  )}
                  </div>
                </aside>
              </div>
            </section>
          </>
        )}
      </PageTransition>
    </AppShell>
  );
}
