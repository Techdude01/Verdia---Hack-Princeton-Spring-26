"use client";

import { motion } from "framer-motion";
import { Link2, RotateCcw } from "lucide-react";
import { useState } from "react";

import { useApi } from "@/lib/api";

const RESETTABLE_MERCHANTS: { id: number; name: string }[] = [
  { id: 19, name: "DoorDash" },
  { id: 36, name: "Uber Eats" },
];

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
    product?: string;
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

function resolveMerchantId(merchantId?: number, payload?: unknown): number | null {
  if (typeof merchantId === "number" && Number.isFinite(merchantId)) {
    return merchantId;
  }
  if (!payload || typeof payload !== "object") {
    return null;
  }

  const candidate = (payload as { merchant_id?: unknown; merchantId?: unknown }).merchant_id
    ?? (payload as { merchant_id?: unknown; merchantId?: unknown }).merchantId;

  if (typeof candidate === "number" && Number.isFinite(candidate)) {
    return candidate;
  }
  if (typeof candidate === "string" && candidate.trim()) {
    const parsed = Number.parseInt(candidate, 10);
    if (Number.isFinite(parsed)) {
      return parsed;
    }
  }
  return null;
}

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

export function KnotLinkButton({ onLinkedAction }: { onLinkedAction?: () => void }) {
  const { request } = useApi();
  const [loading, setLoading] = useState(false);
  const [resettingId, setResettingId] = useState<number | null>(null);
  const [resetMessage, setResetMessage] = useState<string | null>(null);

  async function handleReset(merchantId: number, merchantName: string) {
    setResettingId(merchantId);
    setResetMessage(null);
    try {
      await request("/patient/knot/disconnect", {
        method: "POST",
        body: JSON.stringify({ merchant_id: merchantId }),
      });
      setResetMessage(`${merchantName} disconnected. Click "Link Purchases" to reconnect.`);
    } catch (e: any) {
      setResetMessage(`Could not reset ${merchantName}: ${e?.message || e}`);
    } finally {
      setResettingId(null);
    }
  }

  async function link() {
    setLoading(true);
    try {
      const res = await request<KnotSessionResponse>("/patient/knot/session", { method: "POST" });
      if (res.stub) {
        console.warn("Knot is not configured in this demo; manual entry remains available.");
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

      const knotapi = getKnotInstance();
      knotapi.open({
        sessionId,
        clientId,
        environment,
        entryPoint: "patient_dashboard",
        merchantIds: DEFAULT_TRANSACTION_LINK_MERCHANT_IDS,
        product: "transaction_link",
        useSearch: true,
        metadata: { source: "patient_dashboard" },
        onSuccess: (details) => {
          console.log("Knot onSuccess", details);
        },
        onError: (errorCode, errorDescription) => {
          const description = describeKnotError(errorCode, errorDescription);
          console.warn("Knot onError", errorCode, errorDescription);
          console.warn(`Knot error: ${description}`);
        },
        onExit: () => {
          setLoading(false);
        },
        onEvent: (event, merchant, merchantId, payload, taskId) => {
          console.log("Knot onEvent", { event, merchant, merchantId, payload, taskId });
          if (event === "AUTHENTICATED") {
            const resolvedMerchantId = resolveMerchantId(merchantId, payload);
            if (resolvedMerchantId) {
              void request("/patient/knot/sync", {
                method: "POST",
                body: JSON.stringify({
                  merchant_id: resolvedMerchantId,
                  merchant_name: merchant || undefined,
                }),
                })
                .then((syncRes: any) => {
                  const eventCount = syncRes?.events ?? 0;
                  const transactionCount = syncRes?.transactions ?? 0;
                  console.log(
                    `Synced ${transactionCount} purchases and refreshed ${eventCount} dashboard entries.`
                  );
                  onLinkedAction?.();
                })
                .catch((syncErr: any) => {
                  console.warn(
                    `Connected to ${merchant || "the merchant"}, but sync could not finish: ${syncErr?.message || syncErr}`
                  );
                });
            } else {
              console.warn("Connected, but missing merchant_id in Knot event payload.");
            }
          } else if (event === "REFRESH_SESSION_REQUEST") {
            console.warn("The Knot session is expiring soon. Reopen it if the flow pauses.");
          }
        },
      });
    } catch (e: any) {
      console.error("Failed:", e?.message || e);
    } finally {
      setLoading(false);
    }
  }

  return (
    <motion.div
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.35, ease: "easeOut" }}
      className="relative overflow-hidden rounded-[24px] border border-[rgba(14,116,144,0.22)] bg-[linear-gradient(145deg,rgba(255,255,255,0.96),rgba(236,253,245,0.9))] p-5 shadow-[0_14px_40px_rgba(14,116,144,0.12)] md:p-6"
    >
      <div className="pointer-events-none absolute -right-10 -top-10 h-28 w-28 rounded-full bg-[rgba(16,185,129,0.16)] blur-2xl" />
      <div className="pointer-events-none absolute -bottom-12 left-8 h-24 w-24 rounded-full bg-[rgba(59,130,246,0.16)] blur-2xl" />

      <div className="relative flex items-start justify-between gap-4">
        <div className="flex items-start gap-3">
          <motion.div
            animate={{ y: [0, -2, 0] }}
            transition={{ duration: 2.2, repeat: Infinity, ease: "easeInOut" }}
            className="mt-0.5 grid h-10 w-10 place-items-center rounded-2xl bg-[linear-gradient(160deg,rgba(14,116,144,0.18),rgba(16,185,129,0.2))] text-[rgb(8,47,73)]"
          >
            <Link2 size={17} />
          </motion.div>
          <div className="min-w-0">
            <div className="text-[0.65rem] uppercase tracking-[0.16em] text-[rgb(14,116,144)]">
              Automatic Sync
            </div>
            <div className="mt-1 text-[1.02rem] font-semibold text-[rgb(15,23,42)]">
              Link Purchases With Knot
            </div>
            <div className="mt-1 text-sm text-[rgb(51,65,85)]">
              Connect once and keep activity flowing in real time.
            </div>
          </div>
        </div>
        <div className="rounded-full border border-[rgba(14,116,144,0.22)] bg-white/80 px-2.5 py-1 text-[0.68rem] font-medium uppercase tracking-[0.08em] text-[rgb(14,116,144)]">
          Live
        </div>
      </div>

      <div className="relative mt-5 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <button
          onClick={link}
          disabled={loading}
          className="inline-flex h-12 items-center justify-center rounded-2xl border border-[rgba(14,116,144,0.3)] bg-[linear-gradient(120deg,rgb(14,116,144),rgb(16,185,129))] px-5 font-semibold text-white transition-transform duration-200 hover:-translate-y-0.5 hover:shadow-[0_10px_24px_rgba(14,116,144,0.28)] disabled:translate-y-0 disabled:cursor-not-allowed disabled:opacity-55"
        >
          {loading ? "Opening…" : "Link Purchases"}
        </button>
        <div className="text-xs text-[rgb(71,85,105)]">
          Less manual logging, more automatic updates.
        </div>
      </div>

      <div className="relative mt-4 border-t border-[rgba(14,116,144,0.14)] pt-3">
        <div className="text-[0.65rem] uppercase tracking-[0.16em] text-[rgb(71,85,105)]">
          Stuck on &quot;Card not added&quot;? Reset a merchant
        </div>
        <div className="mt-2 flex flex-wrap gap-2">
          {RESETTABLE_MERCHANTS.map((merchant) => {
            const isResetting = resettingId === merchant.id;
            return (
              <button
                key={merchant.id}
                onClick={() => handleReset(merchant.id, merchant.name)}
                disabled={isResetting}
                className="inline-flex items-center gap-1.5 rounded-full border border-[rgba(14,116,144,0.25)] bg-white/70 px-3 py-1 text-xs font-medium text-[rgb(14,116,144)] transition hover:bg-white disabled:cursor-not-allowed disabled:opacity-60"
              >
                <RotateCcw size={12} />
                {isResetting ? `Resetting ${merchant.name}…` : `Reset ${merchant.name}`}
              </button>
            );
          })}
        </div>
        {resetMessage ? (
          <div className="mt-2 text-xs text-[rgb(51,65,85)]">{resetMessage}</div>
        ) : null}
      </div>

    </motion.div>
  );
}
