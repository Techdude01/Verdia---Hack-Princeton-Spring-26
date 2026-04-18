"use client";

import { useEffect, useState } from "react";

import { LIVE_PULSE_EVENT, LIVE_STATUS_EVENT } from "@/lib/realtime-events";

type LiveState = "connected" | "connecting" | "disconnected";

export function LiveIndicator() {
  const [status, setStatus] = useState<LiveState>("connecting");
  const [pulse, setPulse] = useState(false);

  useEffect(() => {
    const handleStatus = (event: Event) => {
      const detail = (event as CustomEvent<{ status: LiveState }>).detail;
      setStatus(detail?.status ?? "connecting");
    };
    const handlePulse = () => {
      setPulse(true);
      window.setTimeout(() => setPulse(false), 650);
    };

    window.addEventListener(LIVE_STATUS_EVENT, handleStatus);
    window.addEventListener(LIVE_PULSE_EVENT, handlePulse);

    return () => {
      window.removeEventListener(LIVE_STATUS_EVENT, handleStatus);
      window.removeEventListener(LIVE_PULSE_EVENT, handlePulse);
    };
  }, []);

  return (
    <div className="live-indicator" data-status={status} data-pulse={pulse}>
      <span className="live-indicator__dot" />
      <span>{status === "disconnected" ? "Reconnecting..." : "Live"}</span>
    </div>
  );
}
