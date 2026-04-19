"use client";

import { useEffect, useState } from "react";
import { useMotionValue, useReducedMotion, useSpring } from "framer-motion";

import { AnimatedNumber } from "@/components/ui/animated-number";
import { RiskBadge } from "@/components/ui/risk-badge";
import { cnRiskFromBand, riskFromScore } from "@/lib/verdia";

const GAUGE_PATH = "M 30 160 A 130 130 0 0 1 290 160";
const ARC_COLORS = {
  low: "#65a30d",
  medium: "#f97316",
  high: "#dc2626",
} as const;

function clampScore(score: number) {
  return Math.max(0, Math.min(100, score));
}

function hexToRgb(hex: string) {
  const normalized = hex.replace("#", "");
  const value = Number.parseInt(normalized, 16);
  return {
    r: (value >> 16) & 255,
    g: (value >> 8) & 255,
    b: value & 255,
  };
}

function mixChannel(start: number, end: number, amount: number) {
  return Math.round(start + (end - start) * amount);
}

function mixHex(startHex: string, endHex: string, amount: number) {
  const start = hexToRgb(startHex);
  const end = hexToRgb(endHex);
  const toHex = (value: number) => value.toString(16).padStart(2, "0");

  return `#${toHex(mixChannel(start.r, end.r, amount))}${toHex(mixChannel(start.g, end.g, amount))}${toHex(mixChannel(start.b, end.b, amount))}`;
}

function gaugeColorFromScore(score: number) {
  const normalized = clampScore(score) / 100;

  if (normalized <= 0.5) {
    return mixHex(ARC_COLORS.low, ARC_COLORS.medium, normalized / 0.5);
  }

  return mixHex(ARC_COLORS.medium, ARC_COLORS.high, (normalized - 0.5) / 0.5);
}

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
  const clampedScore = clampScore(score);
  const normalizedScore = clampedScore / 100;
  const motionValue = useMotionValue(normalizedScore);
  const spring = useSpring(motionValue, { damping: 30, stiffness: 100 });
  const [progress, setProgress] = useState(clampedScore);
  const arcColor = gaugeColorFromScore(clampedScore);
  const dashLength = Math.max(0, Math.min(100, progress));

  useEffect(() => {
    motionValue.set(normalizedScore);
  }, [motionValue, normalizedScore]);

  useEffect(() => {
    if (prefersReducedMotion) {
      setProgress(clampedScore);
      return;
    }
    const unsubscribe = spring.on("change", (latest) => setProgress(clampScore(latest * 100)));
    return unsubscribe;
  }, [clampedScore, normalizedScore, prefersReducedMotion, spring]);

  return (
    <div className="relative overflow-hidden rounded-[24px] border border-[rgba(14,116,144,0.2)] bg-[linear-gradient(155deg,rgba(255,255,255,0.96),rgba(236,253,245,0.86))] p-5 shadow-[0_14px_36px_rgba(14,116,144,0.12)] md:p-6">
      <div className="pointer-events-none absolute -right-10 -top-10 h-24 w-24 rounded-full bg-[rgba(16,185,129,0.12)] blur-2xl" />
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
        aria-label={`Metabolic risk score: ${clampedScore.toFixed(0)} out of 100, ${risk.toUpperCase()} risk`}
      >
        <title>Metabolic risk gauge</title>
        <desc>A semicircle gauge with a muted full track and a score-based fill that changes from green to red.</desc>
        <path
          d={GAUGE_PATH}
          pathLength={100}
          stroke="rgba(15, 23, 42, 0.08)"
          strokeWidth="22"
          strokeLinecap="round"
          fill="none"
        />
        <path
          d={GAUGE_PATH}
          pathLength={100}
          stroke="rgba(255, 255, 255, 0.98)"
          strokeWidth="18"
          strokeLinecap="round"
          fill="none"
        />
        <path
          d={GAUGE_PATH}
          pathLength={100}
          stroke={arcColor}
          strokeWidth="18"
          strokeLinecap="round"
          fill="none"
          strokeDasharray={`${dashLength} 100`}
          strokeDashoffset={0}
        />
      </svg>

      <div className="text-center">
        <div className="card-value" aria-live="polite">
          <AnimatedNumber value={clampedScore} decimals={0} />
        </div>
        <div className="card-copy">Current rolling score</div>
      </div>
    </div>
  );
}
