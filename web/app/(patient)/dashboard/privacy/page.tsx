"use client";

import Link from "next/link";
import { ArrowLeft } from "lucide-react";
import { PrivacySplitPanel } from "@/components/PrivacySplitPanel";

export default function PrivacyPage() {
  return (
    <main className="min-h-screen px-6 py-8 max-w-6xl mx-auto">
      <div className="flex items-center justify-between mb-8">
        <Link
          href="/dashboard"
          className="flex items-center gap-2 text-electric hover:text-electric-hover transition-colors"
        >
          <ArrowLeft className="w-4 h-4" />
          <span className="text-sm font-medium">Back to Dashboard</span>
        </Link>
      </div>

      <PrivacySplitPanel />

      <div className="mt-8 grid grid-cols-1 md:grid-cols-2 gap-6">
        <div className="panel-glass p-6">
          <h3 className="text-lg font-semibold text-slate-200 mb-3">
            Zero-Knowledge Architecture
          </h3>
          <div className="space-y-3 text-sm text-slate-300">
            <p>
              GlycoBridge uses advanced cryptographic techniques to prove compliance without revealing
              your actual purchase data. Your food choices are scored locally, and only the
              aggregated metabolic health score is transmitted to your insurer.
            </p>
            <p>
              This approach is similar to how modern authentication systems work: the insurer
              can verify you&apos;re making healthy choices without ever seeing what you actually bought.
            </p>
          </div>
        </div>

        <div className="panel-glass p-6">
          <h3 className="text-lg font-semibold text-slate-200 mb-3">
            HIPAA & Privacy Compliance
          </h3>
          <div className="space-y-3 text-sm text-slate-300">
            <p>
              All health data transmission is HIPAA-compliant and encrypted end-to-end. Your
              detailed purchase history never leaves your secure environment.
            </p>
            <p>
              Insurers receive only:
            </p>
            <ul className="list-disc list-inside space-y-1 text-slate-400">
              <li>Anonymized member ID</li>
              <li>Compliance score (0-100)</li>
              <li>Risk band classification</li>
              <li>Cryptographic verification proof</li>
            </ul>
          </div>
        </div>
      </div>

      <div className="mt-8 panel-glass p-8 bg-electric/5 border-electric/20">
        <h3 className="text-lg font-semibold text-electric mb-4">
          Your Data Rights
        </h3>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6 text-sm text-slate-300">
          <div>
            <strong className="text-slate-200">Access:</strong> You can view all your data at any time
            through your dashboard.
          </div>
          <div>
            <strong className="text-slate-200">Deletion:</strong> You can request complete data deletion
            within 30 days.
          </div>
          <div>
            <strong className="text-slate-200">Portability:</strong> Export your complete health record
            in standard formats.
          </div>
          <div>
            <strong className="text-slate-200">Control:</strong> Disconnect merchant accounts or pause
            scoring at any time.
          </div>
        </div>
      </div>
    </main>
  );
}
