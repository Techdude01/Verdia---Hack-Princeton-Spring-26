"use client";

import { useCallback } from "react";
import { useAuth } from "@clerk/nextjs";

function resolveApiUrl() {
  const configured = process.env.NEXT_PUBLIC_API_URL?.trim();
  if (configured) return configured;

  if (typeof window !== "undefined") {
    return `${window.location.protocol}//${window.location.hostname}:8000`;
  }

  return "http://localhost:8000";
}

function isNgrokUrl(url: string): boolean {
  try {
    const parsed = new URL(url);
    return parsed.hostname.endsWith(".ngrok-free.app");
  } catch {
    return false;
  }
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
      const res = await fetch(targetUrl, { ...init, headers });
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
