"use client";

import { useState } from "react";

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
          "Knot sandbox not configured — demo will use manual entry. (Session id: " +
            res.session_id +
            ")"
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
          setMsg("Merchant linked. Knot will begin syncing transactions for this account.");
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
                    `Authenticated with ${merchant || "merchant"}. Synced ${transactionCount} transactions into ${eventCount} scored food events.`
                  );
                })
                .catch((syncErr: any) => {
                  setMsg(
                    `Authenticated with ${merchant || "merchant"}, but post-login sync failed: ${syncErr?.message || syncErr}`
                  );
                });
            }
          } else if (event === "REFRESH_SESSION_REQUEST") {
            setMsg("Knot session is expiring soon. Close and reopen if the flow stalls.");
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
    <div className="panel p-5">
      <div className="text-xs uppercase tracking-wider text-slate-400 mb-3">
        Link your grocery purchases
      </div>
      <button
        onClick={link}
        disabled={loading}
        className="px-4 py-2 rounded-md bg-sky-500 hover:bg-sky-400 text-slate-950 font-medium"
      >
        {loading ? "Opening..." : "Link purchases via Knot"}
      </button>
      {msg && <div className="mt-2 text-xs text-slate-400">{msg}</div>}
    </div>
  );
}
