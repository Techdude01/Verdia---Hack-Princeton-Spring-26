"use client";

import Link from "next/link";

export function InsurerAccessPanel({
  title,
  error,
}: {
  title: string;
  error: string;
}) {
  const copy = error.includes("Requires role 'insurer'")
    ? "Your current session is signed in without insurer access. Switch to an insurer user or head back to the patient dashboard."
    : error;

  return (
    <section className="landing-section">
      <div className="glass-card chart-card span-full">
        <div className="section-heading">
          <div className="card-label">Insurer access required</div>
          <h1 className="section-title">{title}</h1>
          <p className="section-copy">{copy}</p>
        </div>
        <div className="hero-actions">
          <Link href="/dashboard" className="structural-button structural-button--secondary">
            Return to patient view
          </Link>
        </div>
      </div>
    </section>
  );
}
