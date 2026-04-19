"use client";

import { useAuth } from "@clerk/nextjs";
import { useCallback } from "react";

function normalizeApiBase(base: string): string {
  return base.replace(/\/+$/, "");
}

function resolveApiUrl(): string {
  const configured = process.env.NEXT_PUBLIC_API_URL?.trim();
  if (configured) return normalizeApiBase(configured);

  if (typeof window !== "undefined") {
    return `${window.location.protocol}//${window.location.hostname}:8000`;
  }

  return "http://localhost:8000";
}

/** ngrok free tiers show an interstitial unless this header is sent on every request. */
function isNgrokHostname(hostname: string): boolean {
  return (
    hostname.endsWith(".ngrok-free.app") ||
    hostname.endsWith(".ngrok-free.dev") ||
    hostname.includes(".ngrok.io") ||
    hostname.includes(".ngrok.app") ||
    hostname.endsWith(".ngrok.app")
  );
}

function isNgrokUrl(url: string): boolean {
  try {
    return isNgrokHostname(new URL(url).hostname);
  } catch {
    return false;
  }
}

function buildFetchFailureMessage(targetUrl: string): string {
  let apiOrigin = "";
  let pathname = "";
  try {
    const parsed = new URL(targetUrl);
    apiOrigin = parsed.origin;
    pathname = parsed.pathname;
  } catch {
    apiOrigin = targetUrl;
  }
  const isSlowVisionUpload =
    pathname.includes("/patient/food/image") || pathname.includes("/food/image");
  if (isNgrokUrl(targetUrl)) {
    const parts = [
      `Network error calling ${targetUrl}.`,
      "Ngrok: run a tunnel to the API port (e.g. ngrok http 8000), keep that process running, and set NEXT_PUBLIC_API_URL to the https forwarding URL (no trailing slash).",
      `Use https for the API if the web app is https. Open ${apiOrigin}/health — you should see {"ok":true}. Restart the web dev server after changing .env.`,
      "If the API runs in Docker and Ollama is on the host, set OLLAMA_API_URL=http://host.docker.internal:11434/api/chat for the API container.",
    ];
    if (isSlowVisionUpload) {
      parts.push(
        "If /health works but this request fails after waiting: photo scoring runs Ollama and can take minutes; ngrok free often drops long requests. Use NEXT_PUBLIC_API_URL=http://127.0.0.1:8000 from the same machine, increase ngrok’s HTTP timeout, or use a paid ngrok plan.",
      );
    }
    return parts.join(" ");
  }
  return [
    `Network error calling ${targetUrl}.`,
    "Start the API on port 8000, set NEXT_PUBLIC_API_URL to match how the browser reaches it, and restart the web dev server after .env changes.",
    "If the API is in Docker and Ollama is on your host: OLLAMA_API_URL=http://host.docker.internal:11434/api/chat.",
  ].join(" ");
}

export function useApi() {
  const { getToken, userId } = useAuth();

  const request = useCallback(
    async function request<T = any>(
      path: string,
      init: RequestInit = {},
    ): Promise<T> {
      let token: string | null = null;
      try {
        token = await getToken();
      } catch {
        /* Clerk not configured */
      }
      const headers = new Headers(init.headers || {});
      const isFormData = typeof FormData !== "undefined" && init.body instanceof FormData;
      if (token) {
        headers.set("Authorization", `Bearer ${token}`);
      }
      // Always send demo header; backend uses it only when CLERK_JWKS_URL is empty
      const demoId = userId || "demo-patient";
      const role = path.startsWith("/insurer") ? "insurer" : "patient";
      headers.set("X-Demo-User", `${demoId}:${role}:demo@example.com`);
      if (!isFormData && !headers.has("Content-Type")) {
        headers.set("Content-Type", "application/json");
      }
      const targetUrl = `${resolveApiUrl()}${path}`;
      if (isNgrokUrl(targetUrl)) {
        headers.set("ngrok-skip-browser-warning", "true");
      }
      let res: Response;
      try {
        res = await fetch(targetUrl, { ...init, headers });
      } catch (err) {
        const message = err instanceof Error ? err.message : String(err);
        if (message === "Failed to fetch" || message.includes("Load failed")) {
          throw new Error(buildFetchFailureMessage(targetUrl));
        }
        throw err;
      }
      if (!res.ok) {
        const text = await res.text();
        throw new Error(`${res.status} ${res.statusText}: ${text}`);
      }
      return res.json();
    },
    [getToken],
  );

  return { request, userId };
}

export const API_BASE = resolveApiUrl();
