"use client";

import { useMemo, useState } from "react";
import { ChevronDown, ChevronRight, Loader2 } from "lucide-react";
import { motion } from "framer-motion";

import type { FoodEvent } from "@/lib/verdia";
import { deltaFromScore, formatTimestamp, riskFromScore } from "@/lib/verdia";

function merchantInitials(value?: string | null) {
  if (!value) return "MC";
  return value
    .split(" ")
    .map((part) => part.charAt(0))
    .join("")
    .slice(0, 2)
    .toUpperCase();
}

export function EventCard({ event }: { event: FoodEvent }) {
  const [open, setOpen] = useState(false);
  const delta = deltaFromScore(event.score);
  const level = useMemo(() => riskFromScore(event.score ?? 52), [event.score]);
  const sourceLabel = event.source === "image" ? "Image upload" : "Manual entry";
  const isScoringPending =
    event.scoring_status === "pending" || event.scoring_status === "scoring";
  const hasScoringFailed = event.scoring_status === "failed";

  return (
    <motion.article
      layout
      whileHover={{ y: -2 }}
      transition={{ duration: 0.18, ease: "easeOut" }}
      className="event-card"
      data-level={isScoringPending ? "low" : level}
      data-pending={isScoringPending || undefined}
    >
      <div className="event-card__head">
        <div className="merchant-badge">{merchantInitials(event.merchant)}</div>
        <div>
          <div className="font-semibold text-ink">{event.item_name}</div>
          <div className="card-copy">
            {event.merchant || sourceLabel} · {formatTimestamp(event.occurred_at)}
          </div>
        </div>
        {isScoringPending ? (
          <div className="impact-chip" data-positive>
            <Loader2 size={12} className="mr-1 inline animate-spin" />
            Scoring…
          </div>
        ) : (
          <div className="impact-chip" data-positive={delta >= 0}>
            {delta >= 0 ? "+" : ""}
            {delta.toFixed(1)}
          </div>
        )}
      </div>
      <button type="button" className="reasoning-toggle" onClick={() => setOpen((current) => !current)}>
        {open ? <ChevronDown size={14} /> : <ChevronRight size={14} />} Why?
      </button>
      {open ? (
        <div className="reasoning-copy">
          {isScoringPending
            ? "Vision and metabolic scoring are running in the background. The score will update here automatically as soon as it lands."
            : hasScoringFailed
              ? "Background scoring failed for this event. Try uploading the photo again or add it manually."
              : event.reasoning ||
                "The scoring model weighted glycemic load, purchase timing, and repeat behavior to estimate this food event's effect on your rolling risk."}
        </div>
      ) : null}
    </motion.article>
  );
}
