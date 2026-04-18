"use client";

import { useEffect, useMemo, useState } from "react";
import { motion, useMotionValue, useReducedMotion, useSpring } from "framer-motion";

import { AnimatedNumber } from "@/components/ui/animated-number";
import { RiskBadge } from "@/components/ui/risk-badge";
import { cnRiskFromBand, riskFromScore } from "@/lib/verdia";

const GAUGE_PATH = "M 30 160 A 130 130 0 0 1 290 160";
const SEGMENTS = [
  { start: 0, length: 0.34, color: "var(--risk-low)" },
  { start: 0.34, length: 0.33, color: "var(--risk-med)" },
  { start: 0.67, length: 0.33, color: "var(--risk-high)" },
];

export function RiskGauge({
  score,
  band,
  label = "Metabolic risk score",
}: {
  score: number;
  band?: string | null;
  label?: string;
}) {
  const prefersReducedMotion = useReducedMotion();
  const risk = band ? cnRiskFromBand(band) : riskFromScore(score);
  const motionValue = useMotionValue(score / 100);
  const spring = useSpring(motionValue, { damping: 30, stiffness: 100 });
  const [pathLength, setPathLength] = useState(score / 100);

  useEffect(() => {
    motionValue.set(score / 100);
  }, [motionValue, score]);

  useEffect(() => {
    if (prefersReducedMotion) {
      setPathLength(score / 100);
      return;
    }
    const unsubscribe = spring.on("change", (latest) => setPathLength(latest));
    return unsubscribe;
  }, [prefersReducedMotion, score, spring]);

  const riskLabel = useMemo(() => risk.toUpperCase(), [risk]);

  return (
    <div className="glass-card chart-card">
      <div className="toolbar-row">
        <div>
          <div className="card-label">{label}</div>
          <div className="card-copy">Updated in real time as verified food events land.</div>
        </div>
        <RiskBadge level={risk} />
      </div>

      <svg
        viewBox="0 0 320 210"
        role="img"
        aria-label={`Metabolic risk score: ${score.toFixed(0)} out of 100, ${riskLabel} risk`}
      >
        <title>Metabolic risk gauge</title>
        <desc>A three-zone arc gauge showing low, medium, and high risk ranges.</desc>
        <path d={GAUGE_PATH} stroke="rgba(15, 23, 42, 0.08)" strokeWidth="18" strokeLinecap="round" fill="none" />
        {SEGMENTS.map((segment) => (
          <path
            key={segment.color}
            d={GAUGE_PATH}
            fill="none"
            stroke={segment.color}
            strokeWidth="18"
            strokeLinecap="round"
            pathLength={1}
            strokeDasharray={`${segment.length} ${1 - segment.length}`}
            strokeDashoffset={-segment.start}
            opacity="0.25"
          />
        ))}
        <motion.path
          d={GAUGE_PATH}
          fill="none"
          stroke="var(--accent-primary)"
          strokeWidth="14"
          strokeLinecap="round"
          pathLength={1}
          style={{ pathLength }}
        />
      </svg>

      <div className="text-center">
        <div className="card-value" aria-live="polite">
          <AnimatedNumber value={score} decimals={0} />
        </div>
        <div className="card-copy">Current rolling score</div>
      </div>
    </div>
  );
}
