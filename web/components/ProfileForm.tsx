"use client";

import { useState } from "react";
import { useApi } from "@/lib/api";

export type DiabetesStatus = "normal" | "prediabetes" | "diabetes";

export type ProfileShape = {
  age?: number | null;
  weight_kg?: number | null;
  baseline_A1C?: number | null;
  conditions?: string[] | null;
  diabetes_status?: DiabetesStatus | null;
};

const STATUS_OPTIONS: {
  value: DiabetesStatus;
  label: string;
  description: string;
  defaultA1c: number;
}[] = [
  { value: "normal", label: "No diabetes", description: "A1C below 5.7%", defaultA1c: 5.2 },
  { value: "prediabetes", label: "Prediabetes", description: "A1C between 5.7–6.4%", defaultA1c: 6.0 },
  { value: "diabetes", label: "Type 2 Diabetes", description: "Diagnosed T2D, A1C 6.5%+", defaultA1c: 7.2 },
];

function inferStatus(profile: ProfileShape): DiabetesStatus | null {
  if (profile.diabetes_status) return profile.diabetes_status;
  const conditions = profile.conditions || [];
  if (conditions.includes("T2D")) return "diabetes";
  if (conditions.includes("prediabetes")) return "prediabetes";
  if (profile.baseline_A1C != null) return "normal";
  return null;
}

export function ProfileForm({
  initial,
  onSaved,
  submitLabel = "Save changes",
}: {
  initial: ProfileShape;
  onSaved?: (profile: ProfileShape) => void;
  submitLabel?: string;
}) {
  const { request } = useApi();
  const [age, setAge] = useState(initial.age != null ? String(initial.age) : "");
  const [status, setStatus] = useState<DiabetesStatus | null>(inferStatus(initial));
  const [weight, setWeight] = useState(initial.weight_kg != null ? String(initial.weight_kg) : "");
  const [a1c, setA1c] = useState(initial.baseline_A1C != null ? String(initial.baseline_A1C) : "");
  const [a1cTouched, setA1cTouched] = useState(false);
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);

  const ageNum = parseInt(age, 10);
  const ageValid = age !== "" && !isNaN(ageNum) && ageNum >= 18 && ageNum <= 120;
  const weightNum = parseFloat(weight);
  const weightValid = weight === "" || (!isNaN(weightNum) && weightNum >= 20 && weightNum <= 400);
  const a1cNum = parseFloat(a1c);
  const a1cValid = a1c === "" || (!isNaN(a1cNum) && a1cNum >= 3 && a1cNum <= 20);
  const canSubmit = ageValid && weightValid && a1cValid && status !== null && !loading;

  function handleStatus(next: DiabetesStatus) {
    setStatus(next);
    setSaved(false);
    if (!a1cTouched) {
      const opt = STATUS_OPTIONS.find((s) => s.value === next);
      if (opt) setA1c(String(opt.defaultA1c));
    }
  }

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (!canSubmit) return;
    setLoading(true);
    setErr(null);
    setSaved(false);
    try {
      const body: Record<string, unknown> = { age: ageNum, diabetes_status: status };
      if (weight !== "") body.weight_kg = weightNum;
      if (a1c !== "") body.baseline_A1C = a1cNum;
      const res = await request<{ profile: ProfileShape }>("/patient/me/profile", {
        method: "PATCH",
        body: JSON.stringify(body),
      });
      setSaved(true);
      onSaved?.(res.profile);
    } catch (e: unknown) {
      setErr(e instanceof Error ? e.message : "Failed to save profile");
    } finally {
      setLoading(false);
    }
  }

  return (
    <form onSubmit={submit} className="space-y-6">
      <div>
        <label className="block text-sm font-medium text-[var(--color-ink)] mb-2">Age</label>
        <input
          type="number"
          min={18}
          max={120}
          placeholder="e.g. 42"
          value={age}
          onChange={(e) => {
            setAge(e.target.value);
            setSaved(false);
          }}
          className="w-full rounded-2xl border border-[var(--color-border)] bg-white/80 px-4 py-3 text-[var(--color-ink)] placeholder:text-[var(--color-ink-muted)] transition-colors focus:border-[var(--accent-primary)] focus:outline-none"
        />
        {age !== "" && !ageValid ? (
          <p className="mt-1 text-xs text-red-400">Enter an age between 18 and 120.</p>
        ) : null}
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
              onClick={() => handleStatus(opt.value)}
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

      <details className="rounded-2xl border border-[var(--color-border)] bg-white/60 p-4">
        <summary className="cursor-pointer text-sm font-medium text-[var(--color-ink)]">
          Advanced (optional)
        </summary>
        <div className="mt-4 space-y-4">
          <div>
            <label className="block text-sm font-medium text-[var(--color-ink)] mb-2">
              Weight (kg)
            </label>
            <input
              type="number"
              step="0.1"
              min={20}
              max={400}
              placeholder="e.g. 78.5"
              value={weight}
              onChange={(e) => {
                setWeight(e.target.value);
                setSaved(false);
              }}
              className="w-full rounded-2xl border border-[var(--color-border)] bg-white/80 px-4 py-3 text-[var(--color-ink)] placeholder:text-[var(--color-ink-muted)] focus:border-[var(--accent-primary)] focus:outline-none"
            />
            {weight !== "" && !weightValid ? (
              <p className="mt-1 text-xs text-red-400">Enter a weight between 20 and 400 kg.</p>
            ) : null}
          </div>
          <div>
            <label className="block text-sm font-medium text-[var(--color-ink)] mb-2">
              Baseline A1C (%)
            </label>
            <input
              type="number"
              step="0.1"
              min={3}
              max={20}
              placeholder="e.g. 5.4"
              value={a1c}
              onChange={(e) => {
                setA1c(e.target.value);
                setA1cTouched(true);
                setSaved(false);
              }}
              className="w-full rounded-2xl border border-[var(--color-border)] bg-white/80 px-4 py-3 text-[var(--color-ink)] placeholder:text-[var(--color-ink-muted)] focus:border-[var(--accent-primary)] focus:outline-none"
            />
            {a1c !== "" && !a1cValid ? (
              <p className="mt-1 text-xs text-red-400">Enter an A1C between 3.0 and 20.0.</p>
            ) : null}
            <p className="mt-1 text-xs text-[var(--color-ink-muted)]">
              Pre-filled from diabetes status — override if you know your lab value.
            </p>
          </div>
        </div>
      </details>

      {err ? <p className="text-sm text-red-400">{err}</p> : null}
      {saved ? <p className="text-sm text-emerald-500">Profile saved.</p> : null}

      <button
        type="submit"
        disabled={!canSubmit}
        className="w-full inline-flex items-center justify-center rounded-2xl bg-[var(--accent-primary)] px-5 py-3 font-medium text-white shadow-[0_12px_28px_rgba(79,70,229,0.16)] transition-transform transition-colors hover:-translate-y-0.5 hover:bg-indigo-500 disabled:translate-y-0 disabled:cursor-not-allowed disabled:opacity-50"
      >
        {loading ? "Saving…" : submitLabel}
      </button>
    </form>
  );
}
