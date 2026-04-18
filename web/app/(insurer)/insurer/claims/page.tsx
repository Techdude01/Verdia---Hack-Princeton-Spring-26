"use client";

import { useEffect, useState } from "react";
import { ChevronDown, ChevronRight } from "lucide-react";

import { AppShell } from "@/components/layout/app-shell";
import { PageTransition } from "@/components/layout/page-transition";
import { useApi } from "@/lib/api";
import { ClaimRecord, formatCurrency, formatTimestamp } from "@/lib/verdia";
import Link from "next/link";

export default function ClaimsPage() {
  const { request } = useApi();
  const [claims, setClaims] = useState<ClaimRecord[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [open, setOpen] = useState<Record<number, boolean>>({});

  useEffect(() => {
    request<{ items: ClaimRecord[] }>("/insurer/claims?limit=100")
      .then((response) => {
        setClaims(response.items);
        setError(null);
      })
      .catch((nextError) => {
        setClaims([]);
        setError(nextError instanceof Error ? nextError.message : "Unable to load claims.");
      });
  }, [request]);

  return (
    <AppShell role="insurer">
      <PageTransition>
        <section className="landing-section">
          <div className="glass-card chart-card span-full">
            <div className="section-heading">
              <div className="card-label">835 remittance log</div>
              <h1 className="section-title">Claim credit history with expandable remittance detail.</h1>
              <p className="section-copy">Each line item connects a member adjustment to the downstream payment artifact.</p>
            </div>
          </div>
        </section>

        <section className="claims-grid">
          <div className="glass-card claims-card span-full">
            {error ? (
              <div className="section-heading">
                <div className="card-label">Insurer access required</div>
                <h1 className="section-title">This account cannot open the claims view.</h1>
                <p className="section-copy">
                  {error.includes("Requires role 'insurer'")
                    ? "Your current session is signed in as a patient. Use an insurer account to view claim remittance history."
                    : error}
                </p>
                <div className="hero-actions">
                  <Link href="/dashboard" className="structural-button structural-button--secondary">
                    Return to patient view
                  </Link>
                </div>
              </div>
            ) : (
              <div className="claims-list">
                {claims.map((claim) => {
                  const expanded = !!open[claim.id];
                  return (
                    <div key={claim.id} className="surface-card claims-row">
                      <button
                        type="button"
                        className="claims-toggle"
                        onClick={() => setOpen((current) => ({ ...current, [claim.id]: !current[claim.id] }))}
                      >
                        {expanded ? <ChevronDown size={16} /> : <ChevronRight size={16} />}
                        <div>
                          <div className="font-medium text-ink">
                            V-{String(claim.edi835?.interchange_control_number ?? claim.id)}
                          </div>
                          <div className="card-copy">
                            {claim.member_email || `member-${claim.member_id}`} · {formatTimestamp(claim.created_at)}
                          </div>
                        </div>
                        <div className="text-right">
                          <div className="card-label">Credit</div>
                          <div className="font-semibold text-risk-low">{formatCurrency(claim.credit_cents)}</div>
                        </div>
                      </button>
                      {expanded ? <pre className="claims-json">{JSON.stringify(claim.edi835, null, 2)}</pre> : null}
                    </div>
                  );
                })}
                {!claims.length ? <div className="card-copy">No insurer claim adjustments have been generated yet.</div> : null}
              </div>
            )}
          </div>
        </section>
      </PageTransition>
    </AppShell>
  );
}
