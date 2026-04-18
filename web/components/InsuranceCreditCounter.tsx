"use client";

import { useEffect, useState } from "react";
import { TrendingDown } from "lucide-react";
import { formatCents } from "@/lib/utils";

export function InsuranceCreditCounter({
  creditCents,
  baselineCents,
  adjustedCents,
}: {
  creditCents: number;
  baselineCents: number;
  adjustedCents: number;
}) {
  const [displayAmount, setDisplayAmount] = useState(0);

  useEffect(() => {
    // Animate the counter
    const duration = 1000;
    const steps = 30;
    const increment = creditCents / steps;
    let current = 0;

    const timer = setInterval(() => {
      current += increment;
      if (current >= creditCents) {
        setDisplayAmount(creditCents);
        clearInterval(timer);
      } else {
        setDisplayAmount(Math.floor(current));
      }
    }, duration / steps);

    return () => clearInterval(timer);
  }, [creditCents]);

  const savingsPercent = baselineCents > 0 
    ? ((creditCents / baselineCents) * 100).toFixed(1)
    : 0;

  return (
    <div className="panel-glass p-8 flex flex-col transition-smooth relative overflow-hidden">
      {/* Background glow effect */}
      <div className="absolute inset-0 bg-gradient-to-br from-electric/5 to-transparent pointer-events-none" />
      
      <div className="relative">
        <div className="text-xs uppercase tracking-wider text-slate-400 flex items-center gap-2">
          <TrendingDown className="w-4 h-4 text-electric" />
          Insurance Credit This Month
        </div>
        
        <div className="text-5xl font-bold mt-4 tabular-nums text-electric glow-electric animate-pulse-slow">
          {formatCents(displayAmount)}
        </div>
        
        <div className="text-sm text-slate-400 mt-2">
          saved vs baseline premium
        </div>
        
        <div className="mt-6 pt-6 border-t border-white/10">
          <div className="flex justify-between text-sm">
            <span className="text-slate-500">Baseline</span>
            <span className="text-slate-300 tabular-nums">{formatCents(baselineCents)}</span>
          </div>
          <div className="flex justify-between text-sm mt-2">
            <span className="text-slate-500">Adjusted</span>
            <span className="text-electric tabular-nums">{formatCents(adjustedCents)}</span>
          </div>
          <div className="flex justify-between text-sm mt-2 font-semibold">
            <span className="text-electric">Savings</span>
            <span className="text-electric tabular-nums">{savingsPercent}%</span>
          </div>
        </div>
      </div>
    </div>
  );
}
