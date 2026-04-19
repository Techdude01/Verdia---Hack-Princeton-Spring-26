import { motion } from "framer-motion";

import { buildContributionSummary, formatTimestamp, type FoodEvent } from "@/lib/verdia";

export function ScoreExplainCard({ events }: { events: FoodEvent[] }) {
  const { factors, eventCount, rollingScore } = buildContributionSummary(events);
  const roundedRolling = Math.round(rollingScore * 10) / 10;

  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.3, ease: "easeOut" }}
      className="relative overflow-hidden rounded-[24px] border border-[rgba(14,116,144,0.2)] bg-[linear-gradient(155deg,rgba(255,255,255,0.96),rgba(236,253,245,0.86))] p-5 shadow-[0_14px_36px_rgba(14,116,144,0.12)] md:p-6"
    >
      <div className="pointer-events-none absolute -left-10 -top-10 h-24 w-24 rounded-full bg-[rgba(14,116,144,0.12)] blur-2xl" />
      <div>
        <h3 className="explain-title">Why did my score change?</h3>
        <p className="explain-copy">
          Top contributors to your 7-day rolling score, weighted by recency
          (~3-day half-life) and how far each item pulled away from the
          50-point neutral baseline.
        </p>
      </div>
      {factors.length === 0 ? (
        <div className="card-copy mt-3 italic text-[var(--color-ink-muted)]">
          No scored food events in the last 7 days yet. Log a purchase or upload
          a photo to see what is moving your score.
        </div>
      ) : (
        <>
          <div className="event-feed">
            {factors.map((factor, index) => {
              const pushesUp = factor.share > 0;
              const sourceLabel =
                factor.source === "knot"
                  ? factor.merchant ?? "Linked merchant"
                  : factor.source === "image"
                    ? "Photo upload"
                    : factor.merchant ?? "Manual entry";
              return (
                <div key={`${factor.label}-${index}`} className="factor-row">
                  <span className="factor-icon" aria-hidden>
                    {factor.icon}
                  </span>
                  <div>
                    <div className="factor-label">{factor.label}</div>
                    <div className="factor-meta">
                      {pushesUp ? "Raised" : "Lowered"} risk
                      <span className="factor-meta__dot" aria-hidden>
                        ·
                      </span>
                      Score {factor.score}
                      <span className="factor-meta__dot" aria-hidden>
                        ·
                      </span>
                      {sourceLabel}
                      <span className="factor-meta__dot" aria-hidden>
                        ·
                      </span>
                      {formatTimestamp(factor.occurredAt)}
                    </div>
                    <div className="factor-bar" data-direction={pushesUp ? "up" : "down"}>
                      <span style={{ width: `${factor.weight}%` }} />
                    </div>
                  </div>
                  <span className="factor-share" data-direction={pushesUp ? "up" : "down"}>
                    {pushesUp ? "+" : "−"}
                    {factor.weight}%
                  </span>
                </div>
              );
            })}
          </div>
          <div className="card-copy mt-3 text-[var(--color-ink-muted)]">
            Reducer: <strong>Σ(wᵢ · sᵢ) / Σ wᵢ = {roundedRolling}</strong> across{" "}
            {eventCount} scored event{eventCount === 1 ? "" : "s"} in the last 7 days.
          </div>
        </>
      )}
    </motion.div>
  );
}
