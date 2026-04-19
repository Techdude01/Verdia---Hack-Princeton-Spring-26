"use client";

import { motion } from "framer-motion";

import type { InsurerMember } from "@/lib/verdia";
import { cnRiskFromBand, premiumDelta } from "@/lib/verdia";

export function CohortHeatmap({
  members,
  columns = 8,
  onSelect,
}: {
  members: InsurerMember[];
  columns?: number;
  onSelect: (member: InsurerMember, anchorRect?: DOMRect) => void;
}) {
  return (
    <div className="heatmap-grid" style={{ gridTemplateColumns: `repeat(${columns}, minmax(0, 1fr))` }}>
      {members.map((member) => (
        <motion.button
          key={member.id}
          type="button"
          className="heatmap-cell"
          data-level={cnRiskFromBand(member.risk_band)}
          onClick={(event) => onSelect(member, event.currentTarget.getBoundingClientRect())}
          whileHover={{ scale: 1.04 }}
          whileTap={{ scale: 0.98 }}
          transition={{ duration: 0.14, ease: "easeOut" }}
          aria-label={`Member ${member.id}, score ${member.rolling_score ?? 0}, premium delta ${premiumDelta(member) / 100}`}
        >
          <span className="sr-only">{member.email || `member-${member.id}`}</span>
        </motion.button>
      ))}
    </div>
  );
}
