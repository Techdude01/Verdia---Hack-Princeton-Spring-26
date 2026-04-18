"use client";

import { useEffect, useState } from "react";

import { ProfileForm, type ProfileShape } from "@/components/ProfileForm";
import { useApi } from "@/lib/api";

export function HealthProfilePanel() {
  const { request } = useApi();
  const [profile, setProfile] = useState<ProfileShape | null>(null);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    request<{ profile: ProfileShape | null }>("/patient/me").then(
      (res) => setProfile(res.profile ?? {}),
      (e: unknown) => setErr(e instanceof Error ? e.message : "Failed to load profile"),
    );
  }, [request]);

  return (
    <div className="p-2">
      <h2 className="text-lg font-semibold text-[var(--color-ink)] mb-1">Health profile</h2>
      <p className="text-sm text-[var(--color-ink-soft)] mb-4">
        Update your age and diabetes status to refine metabolic risk scoring and premium
        adjustments.
      </p>
      {err ? <p className="text-sm text-red-400">{err}</p> : null}
      {!profile && !err ? (
        <p className="text-sm text-[var(--color-ink-muted)]">Loading…</p>
      ) : null}
      {profile ? <ProfileForm initial={profile} /> : null}
    </div>
  );
}
