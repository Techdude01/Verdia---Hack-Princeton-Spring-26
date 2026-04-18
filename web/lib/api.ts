"use client";

import { useCallback } from "react";
import { useAuth } from "@clerk/nextjs";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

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
      if (token) {
        headers.set("Authorization", `Bearer ${token}`);
      }
      // Always send demo header; backend uses it only when CLERK_JWKS_URL is empty
      const demoId = userId || "demo-patient";
      const role = path.startsWith("/insurer") ? "insurer" : "patient";
      headers.set("X-Demo-User", `${demoId}:${role}:demo@example.com`);
      headers.set("Content-Type", "application/json");
      const res = await fetch(`${API_URL}${path}`, { ...init, headers });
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

export const API_BASE = API_URL;
