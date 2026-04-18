import Link from "next/link";
import { ArrowRight } from "lucide-react";

const items = [
  {
    href: "/dashboard#overview",
    title: "Score updated",
    text: "Your metabolic risk dropped 4.2 points this week",
  },
  {
    href: "/dashboard#timeline",
    title: "New food event detected",
    text: "Review your McDonald's purchase impact",
  },
  {
    href: "/insurer#claims-impact",
    title: "Insurer dashboard",
    text: "Q3 cohort risk report now available",
  },
  {
    href: "/dashboard#live",
    title: "Real-time scoring active",
    text: "Socket.IO connected",
  },
];

export function AnnouncementTicker() {
  const duplicated = [...items, ...items];

  return (
    <div className="announcement-ticker">
      <div className="announcement-ticker__track">
        {duplicated.map((item, index) => (
          <Link key={`${item.title}-${index}`} href={item.href} className="announcement-ticker__item">
            <span>{["🧬", "🛒", "📊", "⚡"][index % 4]}</span>
            <strong>{item.title}</strong>
            <span>{item.text}</span>
            <ArrowRight size={12} />
            <span className="announcement-ticker__dot" />
          </Link>
        ))}
      </div>
    </div>
  );
}
