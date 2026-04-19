"use client";

import Link from "next/link";

export function PatientAccessPanel({
  title,
  error,
}: {
  title: string;
  error: string;
}) {
  const copy = error.includes("Requires role 'patient'")
    ? "Your current session is signed in without patient access. Switch to a patient user or head to the insurer dashboard."
    : error;

  return (
    <section className="landing-section">
      <div className="glass-card chart-card span-full">
        <div className="section-heading">
          <div className="card-label">Patient access required</div>
          <h1 className="section-title">{title}</h1>
          <p className="section-copy">{copy}</p>
        </div>
        <div className="hero-actions">
          <Link href="/insurer" className="structural-button structural-button--secondary">
            Return to insurer view
          </Link>
        </div>
      </div>
    </section>
  );
}