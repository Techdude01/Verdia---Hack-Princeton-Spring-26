"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { UserButton } from "@clerk/nextjs";

import { useApi } from "@/lib/api";
import { useSocket } from "@/lib/socket";
import { ScoreGauge } from "@/components/ScoreGauge";
import { PremiumSavingsCard } from "@/components/PremiumSavingsCard";
import { FoodLogTable } from "@/components/FoodLogTable";
import { ManualFoodForm } from "@/components/ManualFoodForm";
import { KnotLinkButton } from "@/components/KnotLinkButton";

type DashboardData = {
  user: { id: number; email: string | null; profile: any; baseline_premium_cents: number };
  rolling: { score: number; risk_band: string; computed_at: string | null };
  premium: { baseline_cents: number; adjusted_cents: number; credit_cents: number };
  events: any[];
};

export default function PatientDashboard() {
  const { request } = useApi();
  const [data, setData] = useState<DashboardData | null>(null);
  const [err, setErr] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const d = await request<DashboardData>("/patient/dashboard");
      setData(d);
    } catch (e: any) {
      setErr(e.message || "Failed to load");
    }
  }, [request]);

  useEffect(() => {
    load();
  }, [load]);

  const socketRef = useSocket(
    data ? { user_id: data.user.id, role: "patient" } : null
  );

  useEffect(() => {
    const s = socketRef.current;
    if (!s) return;
    const handler = () => load();
    s.on("score_update", handler);
    return () => {
      s.off("score_update", handler);
    };
  }, [socketRef, load]);

  if (err) {
    return (
      <div className="p-10 text-red-400">
        Error loading dashboard: {err}
        <div className="mt-4 text-slate-400 text-sm">
          Make sure the API is running and your Clerk JWT issuer is configured.
        </div>
      </div>
    );
  }
  if (!data) return <div className="p-10 text-slate-400">Loading…</div>;

  return (
    <main className="min-h-screen px-6 py-8 max-w-6xl mx-auto">
      <Header email={data.user.email} />

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-5 mt-6">
        <ScoreGauge score={data.rolling.score} band={data.rolling.risk_band} />
        <PremiumSavingsCard
          baselineCents={data.premium.baseline_cents}
          adjustedCents={data.premium.adjusted_cents}
          creditCents={data.premium.credit_cents}
        />
        <ProfileCard profile={data.user.profile} />
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5 mt-5">
        <ManualFoodForm onAdded={load} />
        <KnotLinkButton />
      </div>

      <div className="mt-5">
        <FoodLogTable events={data.events} />
      </div>
    </main>
  );
}

function Header({ email }: { email: string | null }) {
  return (
    <header className="flex items-center justify-between">
      <div>
        <div className="text-2xl font-semibold tracking-tight">
          Metabolic <span className="text-emerald-400">Circuit Breaker</span>
        </div>
        <div className="text-slate-400 text-sm mt-1">Patient — {email}</div>
      </div>
      <div className="flex items-center gap-4">
        <Link href="/dashboard/trends" className="text-sky-400 hover:text-sky-300 text-sm">
          Trends →
        </Link>
        <Link href="/insurer" className="text-slate-400 hover:text-slate-200 text-sm">
          Insurer view
        </Link>
        <UserButton />
      </div>
    </header>
  );
}

function ProfileCard({ profile }: { profile: any }) {
  if (!profile) return null;
  return (
    <div className="panel p-6">
      <div className="text-xs uppercase tracking-wider text-slate-400">Your profile</div>
      <dl className="mt-3 grid grid-cols-2 gap-3 text-sm">
        <Row label="Age" value={profile.age ?? "—"} />
        <Row label="Baseline A1C" value={profile.baseline_A1C ?? "—"} />
        <Row label="Weight (kg)" value={profile.weight_kg ?? "—"} />
        <Row label="Conditions" value={(profile.conditions || []).join(", ") || "—"} />
      </dl>
    </div>
  );
}

function Row({ label, value }: { label: string; value: any }) {
  return (
    <div>
      <div className="text-slate-500 text-xs">{label}</div>
      <div className="text-slate-200">{String(value)}</div>
    </div>
  );
}
