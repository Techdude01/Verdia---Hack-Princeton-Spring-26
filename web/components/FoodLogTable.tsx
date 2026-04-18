"use client";

import { useState } from "react";
import { ChevronDown, ChevronRight } from "lucide-react";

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

function impactColor(impact?: string | null) {
  if (impact === "high") return "text-red-400";
  if (impact === "medium") return "text-amber-400";
  if (impact === "low") return "text-emerald-400";
  return "text-slate-400";
}

function reasoningLabel(model?: string | null) {
  if (!model) return "AI reasoning";
  if (model === "heuristic-v1") return "Fallback reasoning";
  if (model.includes("K2-Think")) return "K2 Think reasoning";
  return `${model} reasoning`;
}

export function FoodLogTable({ events }: { events: FoodEvent[] }) {
  const [open, setOpen] = useState<Record<number, boolean>>({});
  if (events.length === 0) {
    return (
      <div className="panel p-6 text-slate-400 text-sm">
        No food events yet. Link your purchases via Knot, or log one manually.
      </div>
    );
  }
  return (
    <div className="panel overflow-hidden">
      <div className="px-5 py-3 text-xs uppercase tracking-wider text-slate-400 border-b border-[var(--border)]">
        Recent food events
      </div>
      <div className="divide-y divide-[var(--border)]">
        {events.map((e) => {
          const exp = !!open[e.id];
          return (
            <div key={e.id} className="px-5 py-3">
              <button
                onClick={() => setOpen((o) => ({ ...o, [e.id]: !o[e.id] }))}
                className="w-full flex items-center gap-3 text-left"
              >
                {exp ? <ChevronDown size={16} /> : <ChevronRight size={16} />}
                <div className="flex-1">
                  <div className="font-medium">{e.item_name}</div>
                  <div className="text-xs text-slate-500">
                    {e.merchant || "manual"} · qty {e.quantity} ·{" "}
                    {new Date(e.occurred_at).toLocaleString()}
                  </div>
                </div>
                <div className="tabular-nums text-lg font-semibold">
                  {e.score ?? "—"}
                </div>
                <div className={`ml-3 text-xs uppercase tracking-wide ${impactColor(e.glycemic_impact)}`}>
                  {e.glycemic_impact || "…"}
                </div>
              </button>
              {exp && e.reasoning && (
                <div className="mt-2 ml-7 text-sm text-slate-300 bg-[var(--panel-2)] rounded-md p-3">
                  <div className="text-xs uppercase tracking-wider text-emerald-400 mb-1">
                    {reasoningLabel(e.model)}
                  </div>
                  {e.reasoning}
                </div>
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}
