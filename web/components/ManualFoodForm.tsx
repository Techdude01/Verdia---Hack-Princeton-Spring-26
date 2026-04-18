"use client";

import { useState } from "react";
import { PenLine } from "lucide-react";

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
    <form
      onSubmit={submit}
      className="rounded-[22px] border border-[var(--color-border)] bg-[rgba(255,255,255,0.72)] p-5 shadow-[0_10px_30px_rgba(15,23,42,0.04)] md:p-6"
    >
      <div className="flex items-start gap-3">
        <div className="mt-0.5 grid h-9 w-9 place-items-center rounded-2xl bg-[var(--accent-soft)] text-[var(--accent-primary)]">
          <PenLine size={16} />
        </div>
        <div className="min-w-0">
          <div className="text-[0.68rem] uppercase tracking-[0.16em] text-[var(--color-ink-muted)]">
            Manual entry
          </div>
          <div className="mt-1 text-base font-semibold text-[var(--color-ink)]">
            Log a purchase
          </div>
          <div className="mt-1 text-sm text-[var(--color-ink-soft)]">
            Fast entry for anything you want tracked right away.
          </div>
        </div>
      </div>

      <div className="mt-5 grid gap-3 sm:grid-cols-[minmax(0,1fr)_5rem_auto]">
        <input
          className="min-w-0 rounded-2xl border border-[var(--color-border)] bg-white/80 px-4 py-3 text-[var(--color-ink)] placeholder:text-[var(--color-ink-muted)] transition-colors focus:border-[var(--accent-primary)] focus:outline-none"
          placeholder="e.g. Whole-wheat pasta"
          value={item}
          onChange={(e) => setItem(e.target.value)}
        />
        <input
          type="number"
          min={1}
          step={1}
          className="w-full rounded-2xl border border-[var(--color-border)] bg-white/80 px-4 py-3 text-[var(--color-ink)] transition-colors focus:border-[var(--accent-primary)] focus:outline-none"
          value={qty}
          onChange={(e) => setQty(parseInt(e.target.value || "1", 10))}
        />
        <button
          disabled={loading || !item.trim()}
          className="inline-flex items-center justify-center rounded-2xl bg-[var(--accent-primary)] px-5 py-3 font-medium text-white shadow-[0_12px_28px_rgba(79,70,229,0.16)] transition-transform transition-colors hover:-translate-y-0.5 hover:bg-indigo-500 disabled:translate-y-0 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {loading ? "Adding…" : "Add purchase"}
        </button>
      </div>
      <div className="mt-2 text-xs text-[var(--color-ink-muted)]">Quantity updates the total if you bought more than one.</div>
      {err && <div className="mt-2 text-sm text-red-400">{err}</div>}
    </form>
  );
}
