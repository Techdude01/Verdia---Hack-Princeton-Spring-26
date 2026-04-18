"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { ChevronDown, ChevronRight } from "lucide-react";

import { useApi } from "@/lib/api";
import { formatCents } from "@/lib/utils";

type Claim = {
  id: number;
  member_id: number;
  member_email: string | null;
  credit_cents: number;
  adjusted_premium_cents: number;
  period_start: string;
  period_end: string;
  created_at: string;
  edi835: any;
};

export default function ClaimsPage() {
  const { request } = useApi();
  const [items, setItems] = useState<Claim[]>([]);
  const [open, setOpen] = useState<Record<number, boolean>>({});

  useEffect(() => {
    request<{ items: Claim[] }>("/insurer/claims?limit=100")
      .then((r) => setItems(r.items))
      .catch(console.error);
  }, [request]);

  return (
    <main className="min-h-screen px-6 py-8 max-w-5xl mx-auto">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-semibold tracking-tight">835 remittance log</h1>
        <Link href="/insurer" className="text-sky-400 hover:text-sky-300 text-sm">
          ← Cohort
        </Link>
      </div>

      <div className="panel mt-6 overflow-hidden">
        <div className="divide-y divide-[var(--border)]">
          {items.map((c) => {
            const exp = !!open[c.id];
            return (
              <div key={c.id} className="px-5 py-3">
                <button
                  onClick={() => setOpen((o) => ({ ...o, [c.id]: !o[c.id] }))}
                  className="w-full flex items-center gap-3 text-left"
                >
                  {exp ? <ChevronDown size={16} /> : <ChevronRight size={16} />}
                  <div className="flex-1">
                    <div className="font-medium">
                      MCB-{c.edi835?.interchange_control_number ?? c.id}
                    </div>
                    <div className="text-xs text-slate-500">
                      {c.member_email || `member-${c.member_id}`} ·{" "}
                      {new Date(c.created_at).toLocaleString()}
                    </div>
                  </div>
                  <div className="tabular-nums text-emerald-400 font-semibold">
                    {formatCents(c.credit_cents)}
                  </div>
                </button>
                {exp && (
                  <pre className="mt-2 ml-7 text-xs text-slate-300 bg-[var(--panel-2)] rounded-md p-3 overflow-x-auto">
                    {JSON.stringify(c.edi835, null, 2)}
                  </pre>
                )}
              </div>
            );
          })}
          {items.length === 0 && (
            <div className="px-5 py-6 text-sm text-slate-400">No credits yet.</div>
          )}
        </div>
      </div>
    </main>
  );
}
