export const LIVE_STATUS_EVENT = "verdia:live-status";
export const LIVE_PULSE_EVENT = "verdia:live-pulse";

type LiveStatus = "connected" | "connecting" | "disconnected";

export function emitLiveStatus(status: LiveStatus) {
  if (typeof window === "undefined") return;
  window.dispatchEvent(new CustomEvent(LIVE_STATUS_EVENT, { detail: { status } }));
}

export function emitLivePulse() {
  if (typeof window === "undefined") return;
  window.dispatchEvent(new CustomEvent(LIVE_PULSE_EVENT));
}
