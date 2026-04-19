"use client";

type MerchantLogoSpec = {
  initials: string;
  bg: string;
  fg: string;
  monogram: string;
};

const MERCHANT_LOGOS: Record<string, MerchantLogoSpec> = {
  doordash: { initials: "DD", bg: "#EB1700", fg: "#FFFFFF", monogram: "D" },
  ubereats: { initials: "UE", bg: "#06C167", fg: "#000000", monogram: "U" },
  "uber eats": { initials: "UE", bg: "#06C167", fg: "#000000", monogram: "U" },
  instacart: { initials: "IC", bg: "#43B02A", fg: "#FFFFFF", monogram: "I" },
  walmart: { initials: "WM", bg: "#0071DC", fg: "#FFFC00", monogram: "W" },
  amazon: { initials: "AM", bg: "#131A22", fg: "#FF9900", monogram: "A" },
  target: { initials: "TG", bg: "#CC0000", fg: "#FFFFFF", monogram: "T" },
  costco: { initials: "CO", bg: "#005DAA", fg: "#E31837", monogram: "C" },
  gopuff: { initials: "GP", bg: "#7E22CE", fg: "#FFFFFF", monogram: "G" },
};

function normalize(name?: string | null): string {
  if (!name) return "";
  return name.toLowerCase().replace(/[^a-z]/g, "");
}

function fallbackInitials(name?: string | null): string {
  if (!name) return "MC";
  return name
    .split(/\s+/)
    .map((part) => part.charAt(0))
    .join("")
    .slice(0, 2)
    .toUpperCase();
}

export function MerchantLogo({
  merchant,
  size = 36,
}: {
  merchant?: string | null;
  size?: number;
}) {
  const key = normalize(merchant);
  const spec = key ? MERCHANT_LOGOS[key] : undefined;
  if (spec) {
    return (
      <div
        className="flex shrink-0 items-center justify-center rounded-2xl font-bold"
        style={{
          width: size,
          height: size,
          background: spec.bg,
          color: spec.fg,
          fontSize: size * 0.5,
          letterSpacing: "-0.02em",
        }}
        aria-label={merchant ?? undefined}
      >
        {spec.monogram}
      </div>
    );
  }
  return <div className="merchant-badge">{fallbackInitials(merchant)}</div>;
}
