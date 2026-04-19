"use client";

import { useState } from "react";
import { motion } from "framer-motion";
import { Camera, Loader2, PenLine } from "lucide-react";

import { useApi } from "@/lib/api";

export function ManualFoodForm({ onAddedAction }: { onAddedAction: () => void }) {
  const { request } = useApi();
  const [item, setItem] = useState("");
  const [qty, setQty] = useState(1);
  const [qtyEdited, setQtyEdited] = useState(false);
  const [loading, setLoading] = useState(false);
  const [imageLoading, setImageLoading] = useState(false);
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
      setQtyEdited(false);
      onAddedAction();
    } catch (e: any) {
      setErr(e.message || "Failed");
    } finally {
      setLoading(false);
    }
  }

  async function uploadImage(file: File | null) {
    if (!file) return;
    setImageLoading(true);
    setErr(null);
    try {
      const formData = new FormData();
      formData.append("image", file);
      if (qtyEdited) {
        formData.append("quantity_override", String(qty));
      }
      if (item.trim()) formData.append("item_hint", item.trim());
      const response = await request<any>("/patient/food/image", {
        method: "POST",
        body: formData,
      });
      if (response?.requires_confirmation) {
        const suggested = response?.suggested || {};
        if (typeof suggested.item_name === "string" && suggested.item_name.trim()) {
          setItem(suggested.item_name.trim());
        }
        if (typeof suggested.quantity === "number" && Number.isFinite(suggested.quantity)) {
          setQty(Math.max(0.25, suggested.quantity));
          setQtyEdited(false);
        }
        setErr("Low confidence image detection. Review/edit item + quantity, then tap Add purchase.");
        return;
      }
      onAddedAction();
    } catch (e: any) {
      setErr(e.message || "Image upload failed");
    } finally {
      setImageLoading(false);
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
          min={0.25}
          step={0.25}
          className="w-full rounded-2xl border border-[var(--color-border)] bg-white/80 px-4 py-3 text-[var(--color-ink)] transition-colors focus:border-[var(--accent-primary)] focus:outline-none"
          value={qty}
          onChange={(e) => {
            const parsed = parseFloat(e.target.value || "1");
            setQty(Number.isFinite(parsed) ? parsed : 1);
            setQtyEdited(true);
          }}
        />
        <button
          disabled={loading || imageLoading || !item.trim()}
          className="inline-flex items-center justify-center rounded-2xl border border-[rgba(14,116,144,0.3)] bg-[linear-gradient(120deg,rgb(14,116,144),rgb(16,185,129))] px-5 py-3 font-semibold text-white shadow-[0_10px_24px_rgba(14,116,144,0.24)] transition-transform duration-200 hover:-translate-y-0.5 disabled:translate-y-0 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {loading ? "Adding…" : "Add purchase"}
        </button>
      </div>
      <div className="mt-3 flex flex-wrap items-center gap-3">
        <label className="inline-flex cursor-pointer items-center gap-2 rounded-xl border border-[var(--color-border)] bg-white/80 px-3 py-2 text-xs font-medium text-[var(--color-ink-soft)] transition-colors hover:border-[var(--accent-primary)]">
          {imageLoading ? <Loader2 size={14} className="animate-spin" /> : <Camera size={14} />}
          {imageLoading ? "Scanning photo…" : "Upload / take photo"}
          <input
            type="file"
            accept="image/*"
            capture="environment"
            className="hidden"
            disabled={loading || imageLoading}
            onChange={(e) => {
              const file = e.target.files?.[0] ?? null;
              void uploadImage(file);
              e.currentTarget.value = "";
            }}
          />
        </label>
        <div className="text-xs text-[var(--color-ink-muted)]">
          Quantity updates totals. Low-confidence photo detections require your confirmation before scoring.
        </div>
      </div>
      {err && <div className="mt-2 text-sm text-red-400">{err}</div>}
    </motion.form>
  );
}
