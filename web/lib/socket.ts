"use client";

import { useEffect, useRef } from "react";
import { io, Socket } from "socket.io-client";

const WS_URL = process.env.NEXT_PUBLIC_WS_URL || "ws://localhost:8000";

export function useSocket(auth: { user_id?: number | string; role?: string } | null) {
  const ref = useRef<Socket | null>(null);

  useEffect(() => {
    if (!auth?.user_id) return;
    const s = io(WS_URL, {
      path: "/socket.io",
      transports: ["websocket"],
      auth,
    });
    ref.current = s;
    return () => {
      s.disconnect();
      ref.current = null;
    };
  }, [auth?.user_id, auth?.role]);

  return ref;
}
