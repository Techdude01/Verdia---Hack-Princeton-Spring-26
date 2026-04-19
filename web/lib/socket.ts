"use client";

import { useEffect, useRef, useState } from "react";
import { io, Socket } from "socket.io-client";

function normalizeSocketBaseUrl(value: string): string {
  if (typeof URL !== "undefined" && URL.canParse(value)) {
    const parsed = new URL(value);
    return parsed.toString().replace(/\/$/, "");
  }
  return value;
}

function resolveWsUrl(): string {
  const configuredWs = process.env.NEXT_PUBLIC_WS_URL?.trim();
  if (configuredWs) {
    return normalizeSocketBaseUrl(configuredWs);
  }

  const configuredApi = process.env.NEXT_PUBLIC_API_URL?.trim();
  if (configuredApi) {
    return normalizeSocketBaseUrl(configuredApi);
  }

  if (typeof window !== "undefined") {
    const protocol = window.location.protocol === "https:" ? "https:" : "http:";
    return `${protocol}//${window.location.hostname}:8000`;
  }

  return "http://localhost:8000";
}

const WS_URL = resolveWsUrl();

export type SocketStatus = "connecting" | "connected" | "disconnected";

export function useSocket(auth: { user_id?: number | string; role?: string } | null) {
  const [socket, setSocket] = useState<Socket | null>(null);
  const [status, setStatus] = useState<SocketStatus>(auth?.user_id ? "connecting" : "disconnected");
  const activeSocketRef = useRef<Socket | null>(null);

  useEffect(() => {
    if (!auth?.user_id) {
      if (activeSocketRef.current) {
        activeSocketRef.current.disconnect();
        activeSocketRef.current = null;
      }
      setSocket(null);
      setStatus("disconnected");
      return;
    }

    const current = io(WS_URL, {
      path: "/socket.io",
      // Use direct WebSocket transport to avoid ngrok browser warning interception on polling.
      transports: ["websocket"],
      auth,
    });
    activeSocketRef.current = current;

    setSocket(current);
    setStatus(current.connected ? "connected" : "connecting");

    const onConnect = () => {
      if (activeSocketRef.current !== current) return;
      setStatus("connected");
    };
    const onDisconnect = () => {
      if (activeSocketRef.current !== current) return;
      setStatus("disconnected");
    };
    const onConnectError = () => {
      if (activeSocketRef.current !== current) return;
      setStatus("connecting");
    };

    current.on("connect", onConnect);
    current.on("disconnect", onDisconnect);
    current.on("connect_error", onConnectError);
    current.on("reconnect_attempt", onConnectError);

    return () => {
      current.off("connect", onConnect);
      current.off("disconnect", onDisconnect);
      current.off("connect_error", onConnectError);
      current.disconnect();
      if (activeSocketRef.current === current) {
        activeSocketRef.current = null;
        setSocket(null);
        setStatus("disconnected");
      }
    };
  }, [auth?.role, auth?.user_id]);

  return { socket, status };
}
