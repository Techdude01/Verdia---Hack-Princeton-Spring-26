"use client";

import { useState } from "react";
import { useApi } from "@/lib/api";

export function KnotLinkButton() {
  const { request } = useApi();
  const [loading, setLoading] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);

  async function link() {
    setLoading(true);
    setMsg(null);
    try {
      const res = await request<any>("/patient/knot/session", { method: "POST" });
      if (res.stub) {
        setMsg(
          "Knot sandbox not configured — demo will use manual entry. (Session id: " +
            res.session_id +
            ")"
        );
      } else {
        setMsg(`Knot session ready (id: ${res.session_id}). Open the Link SDK to continue.`);
      }
    } catch (e: any) {
      setMsg("Failed: " + (e.message || e));
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="panel p-5">
      <div className="text-xs uppercase tracking-wider text-slate-400 mb-3">
        Link your grocery purchases
      </div>
      <button
        onClick={link}
        disabled={loading}
        className="px-4 py-2 rounded-md bg-sky-500 hover:bg-sky-400 text-slate-950 font-medium"
      >
        {loading ? "Opening…" : "Link purchases via Knot"}
      </button>
      {msg && <div className="mt-2 text-xs text-slate-400">{msg}</div>}
    </div>
  );
}
