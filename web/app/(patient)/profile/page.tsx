"use client";

import { useEffect, useState } from "react";

import { AppShell } from "@/components/layout/app-shell";
import { PageTransition } from "@/components/layout/page-transition";
import { ProfileForm, type ProfileShape } from "@/components/ProfileForm";
import { useApi } from "@/lib/api";

export default function ProfilePage() {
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
    <AppShell role="patient">
      <PageTransition>
        <section className="landing-section" id="profile">
          <div className="glass-card chart-card span-full pad-card">
            <div className="toolbar-row">
              <div className="section-heading">
                <div className="card-label">Profile</div>
                <h1 className="section-title">Your health profile</h1>
                <p className="section-copy">
                  Keep your age and health status up to date so your metabolic risk score and
                  premium adjustments stay accurate.
                </p>
              </div>
            </div>
            {err ? <p className="text-sm text-red-400 mb-4">{err}</p> : null}
            {!profile && !err ? (
              <p className="text-sm text-[var(--color-ink-muted)]">Loading…</p>
            ) : null}
            {profile ? (
              <div className="max-w-xl">
                <ProfileForm initial={profile} />
              </div>
            ) : null}
          </div>
        </section>
      </PageTransition>
    </AppShell>
  );
}
