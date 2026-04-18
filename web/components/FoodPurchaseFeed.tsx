"use client";

import { useState } from "react";
import { ChevronDown, ChevronRight, ShoppingBag } from "lucide-react";

type FoodEvent = {
  id: number;
  item_name: string;
  merchant?: string | null;
  quantity: number;
  source: string;
  occurred_at: string;
  score?: number | null;
  glycemic_impact?: string | null;
  reasoning?: string | null;
  model?: string | null;
};

function impactBadge(impact?: string | null, score?: number | null) {
  if (impact === "high") {
    return (
      <div className="px-3 py-1 rounded-full text-xs font-semibold bg-red-500/20 text-red-400 border border-red-500/30">
        HIGH IMPACT
      </div>
    );
  }
  if (impact === "medium") {
    return (
      <div className="px-3 py-1 rounded-full text-xs font-semibold bg-amber-500/20 text-amber-400 border border-amber-500/30">
        MEDIUM IMPACT
      </div>
    );
  }
  if (impact === "low") {
    return (
      <div className="px-3 py-1 rounded-full text-xs font-semibold bg-electric/20 text-electric border border-electric/30">
        LOW IMPACT
      </div>
    );
  }
  return (
    <div className="px-3 py-1 rounded-full text-xs font-semibold bg-slate-500/20 text-slate-400 border border-slate-500/30">
      ANALYZING...
    </div>
  );
}

export function FoodPurchaseFeed({ events }: { events: FoodEvent[] }) {
  const [expanded, setExpanded] = useState<Record<number, boolean>>({});

  if (events.length === 0) {
    return (
      <div className="panel-glass p-8 text-center">
        <ShoppingBag className="w-12 h-12 mx-auto text-slate-600 mb-3" />
        <div className="text-slate-400 text-sm">
          No food events yet. Link your purchases via Knot, or log one manually.
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-3">
      <div className="text-xs uppercase tracking-wider text-slate-400 mb-4">
        Recent Food Purchases
      </div>
      
      {events.map((event) => {
        const isExpanded = !!expanded[event.id];
        return (
          <div
            key={event.id}
            className="panel-glass p-4 transition-smooth hover:border-electric/30"
          >
            <button
              onClick={() => setExpanded((prev) => ({ ...prev, [event.id]: !prev[event.id] }))}
              className="w-full flex items-start gap-4 text-left"
            >
              <div className="mt-1">
                {isExpanded ? (
                  <ChevronDown className="w-4 h-4 text-slate-400" />
                ) : (
                  <ChevronRight className="w-4 h-4 text-slate-400" />
                )}
              </div>
              
              <div className="flex-1 min-w-0">
                <div className="font-semibold text-slate-200">{event.item_name}</div>
                <div className="text-xs text-slate-500 mt-1 flex items-center gap-2">
                  <span>{event.merchant || "manual"}</span>
                  <span>•</span>
                  <span>qty {event.quantity}</span>
                  <span>•</span>
                  <span>{new Date(event.occurred_at).toLocaleString()}</span>
                </div>
              </div>
              
              <div className="flex items-center gap-3">
                <div className="text-2xl font-bold tabular-nums text-electric">
                  {event.score ?? "—"}
                </div>
                {impactBadge(event.glycemic_impact, event.score)}
              </div>
            </button>
            
            {isExpanded && event.reasoning && (
              <div className="mt-4 ml-8 p-4 bg-slate-900/50 rounded-lg border border-electric/20">
                <div className="text-xs uppercase tracking-wider text-electric mb-2">
                  AI Analysis
                </div>
                <div className="text-sm text-slate-300 leading-relaxed">
                  {event.reasoning}
                </div>
                {event.model && (
                  <div className="text-xs text-slate-500 mt-2">
                    Model: {event.model}
                  </div>
                )}
              </div>
            )}
          </div>
        );
      })}
    </div>
  );
}
