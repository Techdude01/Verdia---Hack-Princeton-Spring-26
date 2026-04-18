"use client";

import { useState } from "react";
import { useApi } from "@/lib/api";

export function ManualFoodForm({ onAdded }: { onAdded: () => void }) {
  const { request } = useApi();
  const [item, setItem] = useState("");
  const [qty, setQty] = useState(1);
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!item.trim()) return;
    setLoading(true);
    setErr(null);
    try {
      await request("/patient/food", {
        method: "POST",
        body: JSON.stringify({ item_name: item, quantity: qty }),
      });
      setItem("");
      setQty(1);
      onAdded();
    } catch (e: any) {
      setErr(e.message || "Failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <form onSubmit={submit} className="panel p-5">
      <div className="text-xs uppercase tracking-wider text-slate-400 mb-3">
        Log a purchase manually
      </div>
      <div className="flex gap-2">
        <input
          className="flex-1 bg-[var(--panel-2)] border border-[var(--border)] rounded-md px-3 py-2"
          placeholder="e.g., Whole-wheat pasta, Coca-Cola 12oz"
          value={item}
          onChange={(e) => setItem(e.target.value)}
        />
        <input
          type="number"
          min={1}
          step={1}
          className="w-20 bg-[var(--panel-2)] border border-[var(--border)] rounded-md px-3 py-2"
          value={qty}
          onChange={(e) => setQty(parseInt(e.target.value || "1", 10))}
        />
        <button
          disabled={loading || !item.trim()}
          className="px-4 py-2 rounded-md bg-emerald-500 hover:bg-emerald-400 disabled:opacity-50 text-slate-950 font-medium"
        >
          {loading ? "Scoring…" : "Add"}
        </button>
      </div>
      {err && <div className="text-red-400 text-sm mt-2">{err}</div>}
    </form>
  );
}
