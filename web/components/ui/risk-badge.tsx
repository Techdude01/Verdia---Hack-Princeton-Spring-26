import { cn } from "@/lib/utils";
import type { RiskLevel } from "@/lib/verdia";

export function RiskBadge({ level, label }: { level: RiskLevel; label?: string }) {
  return (
    <span className={cn("risk-badge")} data-level={level}>
      {label ?? level}
    </span>
  );
}
