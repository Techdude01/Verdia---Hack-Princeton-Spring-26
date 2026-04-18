"use client";

import Link from "next/link";
import { SignedIn, SignedOut } from "@clerk/nextjs";
import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { ArrowRight, Building2, ShieldCheck, ShoppingCart, Sparkles } from "lucide-react";
import { useEffect, useMemo, useState } from "react";

import { AppShell } from "@/components/layout/app-shell";
import { LogoMark } from "@/components/layout/logo-mark";
import { PageTransition } from "@/components/layout/page-transition";
import { EventCard } from "@/components/ui/event-card";
import { RiskGauge } from "@/components/ui/risk-gauge";
import { ScoreExplainCard } from "@/components/ui/score-explain-card";
import { StructuralButton } from "@/components/ui/structural-button";
import { TrendChart } from "@/components/ui/trend-chart";
import { buildPreviewTrend, type FoodEvent, type InsurerMember } from "@/lib/mcb";

const PREVIEW_EVENTS: FoodEvent[] = [
  {
    id: 1,
    item_name: "McDonald's breakfast combo",
    merchant: "McDonald's",
    quantity: 1,
    source: "knot",
    occurred_at: "2026-04-18T16:58:00.000Z",
    score: 72,
    glycemic_impact: "high",
    reasoning: "High refined carbohydrate load, low protein balance, and repeat frequency pushed this event above your recent baseline.",
  },
  {
    id: 2,
    item_name: "Greek yogurt + berries",
    merchant: "Whole Foods",
    quantity: 1,
    source: "knot",
    occurred_at: "2026-04-18T11:58:00.000Z",
    score: 28,
    glycemic_impact: "low",
    reasoning: "Protein and fiber offset glycemic response, pulling this event below your rolling baseline.",
  },
  {
    id: 3,
    item_name: "Lunch delivery bowl",
    merchant: "DoorDash",
    quantity: 1,
    source: "manual",
    occurred_at: "2026-04-18T00:58:00.000Z",
    score: 58,
    glycemic_impact: "medium",
    reasoning: "Moderate starch load with better macro balance than the average fast-casual order.",
  },
];

const PREVIEW_MEMBERS: InsurerMember[] = Array.from({ length: 49 }, (_, index) => ({
  id: index + 1,
  email: `member-${index + 1}@mcb.demo`,
  profile: { department: ["Care", "Ops", "Finance"][index % 3] },
  rolling_score: 32 + ((index * 7) % 42),
  risk_band: index % 7 === 0 ? "diabetic" : index % 3 === 0 ? "prediabetic" : "normal",
  adjusted_premium_cents: 34800 + index * 45,
  baseline_premium_cents: 33200 + index * 45,
}));

const TRUST_LOGOS = ["Mayo Clinic", "Cleveland Clinic", "Kaiser Permanente", "Aetna", "Oscar Health", "Mount Sinai"];

const FEATURE_DEMOS = [
  {
    icon: ShoppingCart,
    heading: "Real-time metabolic scoring",
    description: "Every verified purchase updates the member's rolling risk profile, so coaching and pricing move with actual behavior instead of annual check-ins.",
  },
  {
    icon: Sparkles,
    heading: "Food event intelligence",
    description: "Every purchase is interpretable. Members can see the exact event, the inferred metabolic weight, and the model's reasoning without leaving the flow.",
  },
  {
    icon: ShieldCheck,
    heading: "Insurer premium alignment",
    description: "Cohort-level risk movement translates into forward-looking premium and claims projections for underwriting and care teams.",
  },
];

export default function Home() {
  const [activePanel, setActivePanel] = useState(0);
  const prefersReducedMotion = useReducedMotion();

  useEffect(() => {
    if (prefersReducedMotion) return;
    const timer = window.setInterval(() => {
      setActivePanel((current) => (current + 1) % 3);
    }, 4200);
    return () => window.clearInterval(timer);
  }, [prefersReducedMotion]);

  return (
    <AppShell role="patient">
      <PageTransition>
        <section className="hero-section" id="overview">
          <div className="hero-copy">
            <div className="hero-overline">Metabolic Circuit Breaker</div>
            <motion.h1
              className="hero-title"
              initial={prefersReducedMotion ? false : { opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: prefersReducedMotion ? 0 : 0.4 }}
            >
              Your body's <em>risk score</em>, explained
            </motion.h1>
            <motion.p
              className="hero-body"
              initial={prefersReducedMotion ? false : { opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: prefersReducedMotion ? 0 : 0.4, delay: 0.06 }}
            >
              See exactly how your food choices connect to your metabolic health and insurance premiums,
              updated in real time for patients and insurers alike.
            </motion.p>
            <motion.div
              className="hero-actions"
              initial={prefersReducedMotion ? false : { opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: prefersReducedMotion ? 0 : 0.4, delay: 0.12 }}
            >
              <SignedIn>
                <StructuralButton href="/dashboard">View my score</StructuralButton>
                <StructuralButton href="/insurer" variant="secondary">
                  Open insurer view
                </StructuralButton>
              </SignedIn>
              <SignedOut>
                <StructuralButton href="/sign-in">View my score</StructuralButton>
                <StructuralButton href="/sign-up" variant="secondary">
                  Request a demo
                </StructuralButton>
              </SignedOut>
            </motion.div>
          </div>

          <div className="preview-wrap">
            <div className="preview-labels">
              {["Real-time risk scoring", "Food event intelligence", "Insurer cohort view"].map((label, index) => (
                <button
                  key={label}
                  type="button"
                  className="preview-label"
                  data-active={activePanel === index}
                  onClick={() => setActivePanel(index)}
                >
                  {label}
                </button>
              ))}
            </div>
            <div className="glass-card preview-panel">
              <AnimatePresence mode="wait">
                {activePanel === 0 ? <RiskPreview key="risk" /> : null}
                {activePanel === 1 ? <TimelinePreview key="timeline" /> : null}
                {activePanel === 2 ? <InsurerPreview key="insurer" /> : null}
              </AnimatePresence>
            </div>
          </div>
        </section>

        <section className="landing-section">
          <div className="glass-card trust-bar span-full">
            <div className="card-label px-5">Used by teams at</div>
            <div className="trust-track px-5 pt-4">
              {[...TRUST_LOGOS, ...TRUST_LOGOS].map((name, index) => (
                <div key={`${name}-${index}`} className="trust-pill">
                  <Building2 size={16} />
                  <span>{name}</span>
                </div>
              ))}
            </div>
          </div>
        </section>

        <section className="landing-section">
          <div className="glass-card feature-triptych">
            {FEATURE_DEMOS.map((feature) => {
              const Icon = feature.icon;
              return (
                <div key={feature.heading} className="feature-column">
                  <Icon size={22} className="text-accent" />
                  <div className="section-heading">
                    <h3 className="text-xl font-semibold">{feature.heading}</h3>
                    <p className="section-copy">{feature.description}</p>
                  </div>
                  <Link href="/dashboard" className="global-nav__link">
                    See it in action <ArrowRight size={14} className="inline" />
                  </Link>
                </div>
              );
            })}
          </div>
        </section>

        <section className="landing-section">
          {FEATURE_DEMOS.map((feature, index) => (
            <motion.div
              key={feature.heading}
              className="demo-section"
              initial={prefersReducedMotion ? false : { opacity: 0, y: 12 }}
              whileInView={{ opacity: 1, y: 0 }}
              viewport={{ once: true, amount: 0.3 }}
              transition={{ duration: prefersReducedMotion ? 0 : 0.35, delay: index * 0.06 }}
            >
              <div className="demo-section__copy">
                <div className="section-heading">
                  <div className="card-label">Connected workflows</div>
                  <h2 className="section-title">{feature.heading}</h2>
                  <p className="section-copy">{feature.description}</p>
                </div>
                <div className="hero-actions">
                  <StructuralButton href={index === 2 ? "/insurer" : "/dashboard"}>
                    Explore feature
                  </StructuralButton>
                </div>
              </div>
              <div className="demo-section__visual">
                <div className="glass-card preview-panel">
                  {index === 0 ? <RiskPreview staticMode /> : null}
                  {index === 1 ? <TimelinePreview staticMode /> : null}
                  {index === 2 ? <InsurerPreview staticMode /> : null}
                </div>
              </div>
            </motion.div>
          ))}
        </section>

        <section className="landing-section">
          <div className="glass-card quote-card span-wide">
            <p className="quote-copy">
              “Metabolic Circuit Breaker gave us a way to connect daily nutrition behavior to premium strategy
              without making the member experience punitive or opaque.”
            </p>
            <div className="card-copy">
              Avery Singh · VP Population Health · <LogoMark className="inline-block h-5 w-5 align-middle" /> Meridian Care
            </div>
          </div>
        </section>

        <section className="landing-section">
          <div className="glass-card final-cta">
            <div className="card-label">Bring your cohort into focus</div>
            <h2 className="section-title">Move from wellness theater to measurable metabolic intervention.</h2>
            <p className="section-copy mx-auto">
              Give members clear score reasoning, give insurers earlier signal, and keep both sides on the same live system.
            </p>
            <div className="hero-actions justify-center">
              <StructuralButton href="/dashboard">Open patient view</StructuralButton>
              <StructuralButton href="/insurer" variant="secondary">
                Open insurer view
              </StructuralButton>
            </div>
          </div>
        </section>
      </PageTransition>
    </AppShell>
  );
}

function RiskPreview({ staticMode = false }: { staticMode?: boolean }) {
  const trend = useMemo(() => buildPreviewTrend(64), []);
  return (
    <motion.div
      className="panel-stack"
      initial={staticMode ? false : { opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -8 }}
      transition={{ duration: 0.3, ease: "easeOut" }}
    >
      <div className="mock-chrome">
        <div className="flex items-center gap-3">
          <LogoMark className="h-6 w-6" />
          <div>
            <div className="font-semibold">Patient Dashboard</div>
            <div className="card-copy">Risk Score</div>
          </div>
        </div>
        <div className="mock-actions">
          <span className="mock-action">Share</span>
          <span className="mock-action">Export</span>
        </div>
      </div>
      <div className="panel-grid-two">
        <RiskGauge score={64} band="prediabetic" />
        <div className="glass-card chart-card">
          <div className="card-label">7-day trend</div>
          <TrendChart data={trend} compact dataKey="score" risk="medium" />
        </div>
      </div>
      <div className="panel-grid-three">
        {PREVIEW_EVENTS.map((event) => (
          <div key={event.id} className="hero-stat">
            <div className="card-label">{event.merchant}</div>
            <div className="font-medium">{event.item_name}</div>
            <div className="card-copy">{event.glycemic_impact} impact</div>
          </div>
        ))}
      </div>
      <ScoreExplainCard events={PREVIEW_EVENTS} />
    </motion.div>
  );
}

function TimelinePreview({ staticMode = false }: { staticMode?: boolean }) {
  return (
    <motion.div
      className="panel-stack"
      initial={staticMode ? false : { opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -8 }}
      transition={{ duration: 0.3, ease: "easeOut" }}
    >
      <div className="mock-chrome">
        <div>
          <div className="font-semibold">Food Timeline</div>
          <div className="card-copy">Event reasoning feed</div>
        </div>
        <div className="mock-action">Realtime</div>
      </div>
      <div className="event-feed">
        {PREVIEW_EVENTS.map((event) => (
          <EventCard key={event.id} event={event} />
        ))}
      </div>
      <div className="hero-stat">
        <div className="card-label">Ask about this purchase...</div>
        <div className="card-copy">“Why did the McDonald's order increase my score more than the lunch bowl?”</div>
      </div>
    </motion.div>
  );
}

function InsurerPreview({ staticMode = false }: { staticMode?: boolean }) {
  const trend = useMemo(() => buildPreviewTrend(58, 8), []);
  const riskCounts = PREVIEW_MEMBERS.reduce(
    (acc, member) => {
      if (member.risk_band === "diabetic") acc.high += 1;
      else if (member.risk_band === "prediabetic") acc.medium += 1;
      else acc.low += 1;
      return acc;
    },
    { low: 0, medium: 0, high: 0 },
  );

  return (
    <motion.div
      className="panel-stack"
      initial={staticMode ? false : { opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -8 }}
      transition={{ duration: 0.3, ease: "easeOut" }}
    >
      <div className="mock-chrome">
        <div>
          <div className="font-semibold">Insurer View</div>
          <div className="card-copy">Cohort monitor</div>
        </div>
        <div className="mock-action">Drill down</div>
      </div>
      <div className="panel-grid-three">
        <div className="hero-stat">
          <div className="card-label">Total members</div>
          <div className="card-value">2,847</div>
        </div>
        <div className="hero-stat">
          <div className="card-label">Avg score</div>
          <div className="card-value">58.4</div>
        </div>
        <div className="hero-stat">
          <div className="card-label">Premium impact</div>
          <div className="card-value">+$48K</div>
        </div>
      </div>
      <div className="heatmap-grid preview-heatmap">
        {PREVIEW_MEMBERS.map((member) => (
          <div key={member.id} className="heatmap-cell" data-level={member.risk_band === "diabetic" ? "high" : member.risk_band === "prediabetic" ? "medium" : "low"} />
        ))}
      </div>
      <div className="panel-grid-two">
        <div className="hero-stat">
          <div className="card-label">Risk band mix</div>
          <div className="card-copy">
            Low {riskCounts.low} · Medium {riskCounts.medium} · High {riskCounts.high}
          </div>
        </div>
        <div className="hero-stat">
          <div className="card-label">Mini trend</div>
          <div className="h-32">
            <TrendChart data={trend} compact dataKey="score" risk="medium" />
          </div>
        </div>
      </div>
    </motion.div>
  );
}
