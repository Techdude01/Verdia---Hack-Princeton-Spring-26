import { motion } from "framer-motion";

import { buildContributionFactors, type FoodEvent } from "@/lib/verdia";

export function ScoreExplainCard({ events }: { events: FoodEvent[] }) {
  const factors = buildContributionFactors(events);

  return (
    <motion.div
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.3, ease: "easeOut" }}
      className="relative overflow-hidden rounded-[24px] border border-[rgba(14,116,144,0.2)] bg-[linear-gradient(155deg,rgba(255,255,255,0.96),rgba(236,253,245,0.86))] p-5 shadow-[0_14px_36px_rgba(14,116,144,0.12)] md:p-6"
    >
      <div className="pointer-events-none absolute -left-10 -top-10 h-24 w-24 rounded-full bg-[rgba(14,116,144,0.12)] blur-2xl" />
      <div>
        <div className="card-label">Why did my score change?</div>
        <div className="card-copy">
          These factors contributed most to the current metabolic risk position.
        </div>
      </div>
      <div className="event-feed">
        {factors.map((factor) => (
          <div key={factor.label} className="factor-row">
            <span>{factor.icon}</span>
            <div>
              <div className="font-medium text-ink">{factor.label}</div>
              <div className="factor-bar">
                <span style={{ width: `${factor.weight}%` }} />
              </div>
            </div>
            <span className="card-label">{factor.weight}%</span>
          </div>
        ))}
      </div>
    </motion.div>
  );
}
