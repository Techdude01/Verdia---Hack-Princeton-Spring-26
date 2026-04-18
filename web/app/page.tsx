import Link from "next/link";
import { SignedIn, SignedOut, SignInButton, UserButton } from "@clerk/nextjs";

export default function Home() {
  return (
    <main className="min-h-screen px-6 py-16 max-w-5xl mx-auto">
      <header className="flex items-center justify-between">
        <div className="text-2xl font-semibold tracking-tight">
          Metabolic <span className="text-emerald-400">Circuit Breaker</span>
        </div>
        <div className="flex items-center gap-3">
          <SignedOut>
            <SignInButton mode="modal">
              <button className="px-4 py-2 rounded-lg bg-emerald-500 hover:bg-emerald-400 text-slate-950 font-medium">
                Sign in
              </button>
            </SignInButton>
          </SignedOut>
          <SignedIn>
            <UserButton />
          </SignedIn>
        </div>
      </header>

      <section className="mt-20">
        <h1 className="text-5xl font-bold leading-tight tracking-tight">
          Verified food purchases → <span className="text-emerald-400">dynamic insurance pricing</span>.
        </h1>
        <p className="mt-6 text-slate-300 max-w-2xl text-lg">
          We replace static wellness discounts with real-time metabolic risk pricing.
          Every grocery purchase is scored by a K2 Think agent for glycemic impact, aggregated into
          a rolling risk band, and translated into a preventive-care credit on your
          monthly premium — before a Type 2 Diabetes diagnosis ever becomes an ESRD claim.
        </p>

        <div className="mt-10 flex gap-4">
          <SignedIn>
            <Link
              href="/dashboard"
              className="px-5 py-3 rounded-lg bg-emerald-500 hover:bg-emerald-400 text-slate-950 font-medium"
            >
              Patient dashboard →
            </Link>
            <Link
              href="/insurer"
              className="px-5 py-3 rounded-lg bg-sky-500 hover:bg-sky-400 text-slate-950 font-medium"
            >
              Insurer dashboard →
            </Link>
          </SignedIn>
          <SignedOut>
            <SignInButton mode="modal">
              <button className="px-5 py-3 rounded-lg bg-emerald-500 hover:bg-emerald-400 text-slate-950 font-medium">
                Get started
              </button>
            </SignInButton>
          </SignedOut>
        </div>
      </section>

      <section className="mt-20 grid grid-cols-1 md:grid-cols-3 gap-5">
        <Card title="Ingest" body="SKU-level purchases via KnotAPI and manual entry." />
        <Card title="Score" body="A K2 Think agent rates each item's metabolic impact with concise reasoning and tool-assisted lookups when needed." />
        <Card title="Price" body="Rolling 7-day score adjusts your premium; insurers see projected claims savings." />
      </section>
    </main>
  );
}

function Card({ title, body }: { title: string; body: string }) {
  return (
    <div className="panel p-5">
      <div className="text-emerald-400 text-sm font-semibold uppercase tracking-wide">{title}</div>
      <div className="mt-2 text-slate-200">{body}</div>
    </div>
  );
}
