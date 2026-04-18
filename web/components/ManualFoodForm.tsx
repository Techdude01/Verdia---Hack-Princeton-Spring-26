"use client";

import { useState } from "react";
import { motion } from "framer-motion";
import { PenLine } from "lucide-react";

import { useApi } from "@/lib/api";

export function ManualFoodForm({ onAddedAction }: { onAddedAction: () => void }) {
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
      onAddedAction();
    } catch (e: any) {
      setErr(e.message || "Failed");
    } finally {
      setLoading(false);
    }
  }

  return (
    <motion.form
      onSubmit={submit}
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.32, ease: "easeOut" }}
      className="relative overflow-hidden rounded-[24px] border border-[rgba(14,116,144,0.2)] bg-[linear-gradient(155deg,rgba(255,255,255,0.96),rgba(236,253,245,0.86))] p-5 shadow-[0_14px_36px_rgba(14,116,144,0.12)] md:p-6"
    >
      <div className="pointer-events-none absolute -right-12 -top-12 h-24 w-24 rounded-full bg-[rgba(16,185,129,0.12)] blur-2xl" />
      <div className="flex items-start gap-3">
        <div className="mt-0.5 grid h-9 w-9 place-items-center rounded-2xl bg-[linear-gradient(160deg,rgba(14,116,144,0.16),rgba(16,185,129,0.2))] text-[rgb(8,47,73)]">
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
          className="inline-flex items-center justify-center rounded-2xl border border-[rgba(14,116,144,0.3)] bg-[linear-gradient(120deg,rgb(14,116,144),rgb(16,185,129))] px-5 py-3 font-semibold text-white shadow-[0_10px_24px_rgba(14,116,144,0.24)] transition-transform duration-200 hover:-translate-y-0.5 disabled:translate-y-0 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {loading ? "Adding…" : "Add purchase"}
        </button>
      </div>
      <div className="mt-2 text-xs text-[var(--color-ink-muted)]">Quantity updates the total if you bought more than one.</div>
      {err && <div className="mt-2 text-sm text-red-400">{err}</div>}
    </motion.form>
  );
}
