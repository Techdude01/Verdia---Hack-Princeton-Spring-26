import { buildContributionFactors, type FoodEvent } from "@/lib/verdia";

export function ScoreExplainCard({ events }: { events: FoodEvent[] }) {
  const factors = buildContributionFactors(events);

  return (
    <div className="glass-card why-card">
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
    </div>
  );
}
