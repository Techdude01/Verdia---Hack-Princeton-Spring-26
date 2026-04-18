"use client";

import { useState } from "react";
import { Link2 } from "lucide-react";

import { useApi } from "@/lib/api";

type KnotSessionResponse = {
  stub?: boolean;
  session?: string;
  session_id?: string;
  client_id?: string;
  environment?: "development" | "production" | string;
};

type KnotInstance = {
  open: (config: {
    sessionId: string;
    clientId: string;
    environment: "development" | "production";
    entryPoint?: string;
    merchantIds?: number[];
    useCategories?: boolean;
    useSearch?: boolean;
    metadata?: Record<string, string>;
    onSuccess?: (details: unknown) => void;
    onError?: (errorCode: string, errorDescription: string) => void;
    onExit?: () => void;
    onEvent?: (
      event: string,
      merchant?: string,
      merchantId?: number,
      payload?: unknown,
      taskId?: string
    ) => void;
  }) => void;
};

declare global {
  interface Window {
    KnotapiJS?: {
      default?: new () => KnotInstance;
    };
  }
}

const DEFAULT_TRANSACTION_LINK_MERCHANT_IDS = [19];

function getKnotInstance(): KnotInstance {
  const KnotapiJS = window.KnotapiJS?.default;
  if (!KnotapiJS) {
    throw new Error("Knot Web SDK not loaded yet. Refresh the page and try again.");
  }
  return new KnotapiJS();
}

function describeKnotError(errorCode: unknown, errorDescription: unknown): string {
  const codeFromObject =
    errorCode && typeof errorCode === "object" && "errorCode" in errorCode
      ? (errorCode as { errorCode?: unknown }).errorCode
      : undefined;
  const messageFromObject =
    errorCode && typeof errorCode === "object" && "message" in errorCode
      ? (errorCode as { message?: unknown }).message
      : undefined;

  const code =
    typeof errorCode === "string"
      ? errorCode
      : typeof codeFromObject === "string"
        ? codeFromObject
        : undefined;
  const message =
    typeof errorDescription === "string"
      ? errorDescription
      : typeof messageFromObject === "string"
        ? messageFromObject
        : undefined;

  if (code && message) return `${code} - ${message}`;
  if (code) return code;
  if (message) return message;
  if (errorCode && typeof errorCode === "object") return JSON.stringify(errorCode);
  return "Unknown SDK initialization error";
}

export function KnotLinkButton() {
  const { request } = useApi();
  const [loading, setLoading] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);

  async function link() {
    setLoading(true);
    setMsg(null);
    try {
      const res = await request<KnotSessionResponse>("/patient/knot/session", { method: "POST" });
      if (res.stub) {
        setMsg(
          "Knot is not configured in this demo, so manual entry stays available."
        );
        return;
      }

      const sessionId = res.session_id || res.session;
      const clientId = res.client_id;
      const environment = res.environment === "production" ? "production" : "development";

      if (!sessionId) {
        throw new Error("Knot session missing session_id.");
      }
      if (!clientId) {
        throw new Error("Knot client ID missing from session response.");
      }

      setMsg("Opening Knot Link...");
      const knotapi = getKnotInstance();
      knotapi.open({
        sessionId,
        clientId,
        environment,
        entryPoint: "patient_dashboard",
        merchantIds: DEFAULT_TRANSACTION_LINK_MERCHANT_IDS,
        useCategories: true,
        useSearch: true,
        metadata: { source: "patient_dashboard" },
        onSuccess: (details) => {
          console.log("Knot onSuccess", details);
          setMsg("Connected. Purchases will keep syncing in real time.");
        },
        onError: (errorCode, errorDescription) => {
          const description = describeKnotError(errorCode, errorDescription);
          console.warn("Knot onError", errorCode, errorDescription);
          setMsg(`Knot error: ${description}`);
        },
        onExit: () => {
          setLoading(false);
          setMsg((current) => current || "Knot closed.");
        },
        onEvent: (event, merchant, merchantId, payload, taskId) => {
          console.log("Knot onEvent", { event, merchant, merchantId, payload, taskId });
          if (event === "AUTHENTICATED") {
            setMsg(
              merchant
                ? `Authenticated with ${merchant}. Waiting for transactions to sync.`
                : "Authenticated. Waiting for transactions to sync."
            );
            if (merchantId) {
              void request("/patient/knot/sync", {
                method: "POST",
                body: JSON.stringify({
                  merchant_id: merchantId,
                  merchant_name: merchant || undefined,
                }),
                })
                .then((syncRes: any) => {
                  const eventCount = syncRes?.events ?? 0;
                  const transactionCount = syncRes?.transactions ?? 0;
                  setMsg(
                    `Synced ${transactionCount} purchases and refreshed ${eventCount} dashboard entries.`
                  );
                })
                .catch((syncErr: any) => {
                  setMsg(
                    `Connected to ${merchant || "the merchant"}, but sync could not finish: ${syncErr?.message || syncErr}`
                  );
                });
            }
          } else if (event === "REFRESH_SESSION_REQUEST") {
            setMsg("The Knot session is expiring soon. Reopen it if the flow pauses.");
          }
        },
      });
    } catch (e: any) {
      setMsg("Failed: " + (e.message || e));
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="rounded-[22px] border border-[var(--color-border)] bg-[rgba(255,255,255,0.62)] p-5 shadow-[0_10px_30px_rgba(15,23,42,0.03)] md:p-6">
      <div className="flex items-start gap-3">
        <div className="mt-0.5 grid h-9 w-9 place-items-center rounded-2xl bg-[rgba(79,70,229,0.08)] text-[var(--accent-primary)]">
          <Link2 size={16} />
        </div>
        <div className="min-w-0">
          <div className="text-[0.68rem] uppercase tracking-[0.16em] text-[var(--color-ink-muted)]">
            Automatic sync
          </div>
          <div className="mt-1 text-base font-semibold text-[var(--color-ink)]">
            Sync purchases via Knot
          </div>
          <div className="mt-1 text-sm text-[var(--color-ink-soft)]">
            Connect once, sync in real time.
          </div>
        </div>
      </div>

      <div className="mt-5 rounded-[20px] border border-dashed border-[var(--color-border)] bg-white/60 p-4">
        <div className="text-sm text-[var(--color-ink-soft)]">
          The sync option is best when you want purchases to appear automatically.
        </div>
        <div className="mt-4 flex flex-col gap-3 sm:flex-row sm:items-center">
          <button
            onClick={link}
            disabled={loading}
            className="inline-flex h-12 items-center justify-center rounded-2xl border border-[var(--color-border-strong)] bg-white/85 px-5 font-medium text-[var(--color-ink)] transition-colors transition-transform hover:-translate-y-0.5 hover:border-[var(--accent-primary)] hover:bg-white disabled:translate-y-0 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {loading ? "Opening…" : "Link purchases via Knot"}
          </button>
          <div className="text-xs text-[var(--color-ink-muted)]">
            Connect once, sync in real time
          </div>
        </div>
      </div>
      {msg && <div className="mt-3 text-sm text-[var(--color-ink-muted)]">{msg}</div>}
    </div>
  );
}
