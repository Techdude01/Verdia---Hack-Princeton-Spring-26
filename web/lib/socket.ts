"use client";

import { useEffect, useState } from "react";
import { io, Socket } from "socket.io-client";

const WS_URL = process.env.NEXT_PUBLIC_WS_URL || "ws://localhost:8000";

export type SocketStatus = "connecting" | "connected" | "disconnected";

export function useSocket(auth: { user_id?: number | string; role?: string } | null) {
  const [socket, setSocket] = useState<Socket | null>(null);
  const [status, setStatus] = useState<SocketStatus>(auth?.user_id ? "connecting" : "disconnected");

  useEffect(() => {
    if (!auth?.user_id) {
      setSocket(null);
      setStatus("disconnected");
      return;
    }

    const current = io(WS_URL, {
      path: "/socket.io",
      transports: ["websocket"],
      auth,
    });

    setSocket(current);
    setStatus("connecting");

    current.on("connect", () => setStatus("connected"));
    current.on("disconnect", () => setStatus("disconnected"));
    current.on("connect_error", () => setStatus("disconnected"));

    return () => {
      current.disconnect();
      setSocket(null);
      setStatus("disconnected");
    };
  }, [auth?.role, auth?.user_id]);

  return { socket, status };
}
