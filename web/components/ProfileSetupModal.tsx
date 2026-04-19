"use client";

import { useState } from "react";
import { useApi } from "@/lib/api";

type DiabetesStatus = "normal" | "prediabetes" | "diabetes";

const STATUS_OPTIONS: { value: DiabetesStatus; label: string; description: string }[] = [
  { value: "normal", label: "No diabetes", description: "No diagnosis, A1C below 5.7%" },
  { value: "prediabetes", label: "Prediabetes", description: "A1C between 5.7–6.4%, or told you're at risk" },
  { value: "diabetes", label: "Type 2 Diabetes", description: "Diagnosed with T2D, A1C 6.5% or higher" },
];

export function ProfileSetupModal({ onComplete }: { onComplete: () => void }) {
  const { request } = useApi();
  const [age, setAge] = useState<string>("");
  const [status, setStatus] = useState<DiabetesStatus | null>(null);
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const ageNum = parseInt(age, 10);
  const ageValid = age !== "" && !isNaN(ageNum) && ageNum >= 18 && ageNum <= 120;
  const canSubmit = ageValid && status !== null && !loading;

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!canSubmit) return;
    setLoading(true);
    setErr(null);
    try {
      await request("/patient/me/profile", {
        method: "PATCH",
        body: JSON.stringify({ age: ageNum, diabetes_status: status }),
      });
      onComplete();
    } catch (e: any) {
      setErr(e.message || "Failed to save profile");
      setLoading(false);
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm p-4">
      <div className="w-full max-w-md rounded-[28px] border border-[var(--color-border)] bg-white shadow-[0_24px_64px_rgba(15,23,42,0.12)] overflow-hidden">
        <div className="px-8 pt-8 pb-2">
          <div className="text-[0.68rem] uppercase tracking-[0.16em] text-[var(--color-ink-muted)]">
            One-time setup
          </div>
          <h2 className="mt-1 text-xl font-semibold text-[var(--color-ink)]">
            Tell us about yourself
          </h2>
          <p className="mt-2 text-sm text-[var(--color-ink-soft)]">
            Your age and diabetes status help us give you accurate metabolic risk scores and insurance adjustments.
            You can update this later from your profile.
          </p>
        </div>

        <form onSubmit={submit} className="px-8 pb-8 pt-6 space-y-6">
          <div>
            <label className="block text-sm font-medium text-[var(--color-ink)] mb-2">
              Age
            </label>
            <input
              type="number"
              min={18}
              max={120}
              placeholder="e.g. 42"
              value={age}
              onChange={(e) => setAge(e.target.value)}
              className="w-full rounded-2xl border border-[var(--color-border)] bg-white/80 px-4 py-3 text-[var(--color-ink)] placeholder:text-[var(--color-ink-muted)] transition-colors focus:border-[var(--accent-primary)] focus:outline-none"
            />
            {age !== "" && !ageValid && (
              <p className="mt-1 text-xs text-red-400">Please enter a valid age between 18 and 120.</p>
            )}
          </div>

          <div>
            <label className="block text-sm font-medium text-[var(--color-ink)] mb-2">
              Diabetes status
            </label>
            <div className="space-y-2">
              {STATUS_OPTIONS.map((opt) => (
                <button
                  key={opt.value}
                  type="button"
                  onClick={() => setStatus(opt.value)}
                  className={[
                    "w-full rounded-2xl border px-4 py-3 text-left transition-colors",
                    status === opt.value
                      ? "border-[var(--accent-primary)] bg-[var(--accent-soft)]"
                      : "border-[var(--color-border)] bg-white/80 hover:border-[var(--accent-primary)]/50",
                  ].join(" ")}
                >
                  <div className="text-sm font-medium text-[var(--color-ink)]">{opt.label}</div>
                  <div className="text-xs text-[var(--color-ink-muted)]">{opt.description}</div>
                </button>
              ))}
            </div>
          </div>

          {err && <p className="text-sm text-red-400">{err}</p>}

          <button
            type="submit"
            disabled={!canSubmit}
            className="w-full inline-flex items-center justify-center rounded-2xl bg-[var(--accent-primary)] px-5 py-3 font-medium text-white shadow-[0_12px_28px_rgba(79,70,229,0.16)] transition-transform transition-colors hover:-translate-y-0.5 hover:bg-indigo-500 disabled:translate-y-0 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {loading ? "Saving…" : "Save and continue"}
          </button>
        </form>
      </div>
    </div>
  );
}
