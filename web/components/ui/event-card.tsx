"use client";

import { useMemo, useState } from "react";
import { ChevronDown, ChevronRight } from "lucide-react";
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

  return (
    <motion.article
      layout
      whileHover={{ y: -2 }}
      transition={{ duration: 0.18, ease: "easeOut" }}
      className="event-card"
      data-level={level}
    >
      <div className="event-card__head">
        <div className="merchant-badge">{merchantInitials(event.merchant)}</div>
        <div>
          <div className="font-semibold text-ink">{event.item_name}</div>
          <div className="card-copy">
            {event.merchant || sourceLabel} · {formatTimestamp(event.occurred_at)}
          </div>
        </div>
        <div className="impact-chip" data-positive={delta >= 0}>
          {delta >= 0 ? "+" : ""}
          {delta.toFixed(1)}
        </div>
      </div>
      <button type="button" className="reasoning-toggle" onClick={() => setOpen((current) => !current)}>
        {open ? <ChevronDown size={14} /> : <ChevronRight size={14} />} Why?
      </button>
      {open ? (
        <div className="reasoning-copy">
          {event.reasoning ||
            "The scoring model weighted glycemic load, purchase timing, and repeat behavior to estimate this food event's effect on your rolling risk."}
        </div>
      ) : null}
    </motion.article>
  );
}
