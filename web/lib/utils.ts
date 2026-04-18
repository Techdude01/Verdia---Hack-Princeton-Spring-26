import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function formatCents(cents: number, opts: { sign?: boolean } = {}): string {
  const abs = Math.abs(cents);
  const whole = Math.floor(abs / 100);
  const frac = String(abs % 100).padStart(2, "0");
  const prefix = opts.sign && cents > 0 ? "+" : cents < 0 ? "-" : "";
  return `${prefix}$${whole.toLocaleString()}.${frac}`;
}

export function bandColor(band?: string | null): string {
  switch (band) {
    case "normal":
      return "text-band-normal";
    case "prediabetic":
      return "text-band-prediabetic";
    case "diabetic":
      return "text-band-diabetic";
    default:
      return "text-slate-500";
  }
}

export function bandBg(band?: string | null): string {
  switch (band) {
    case "normal":
      return "bg-band-normal";
    case "prediabetic":
      return "bg-band-prediabetic";
    case "diabetic":
      return "bg-band-diabetic";
    default:
      return "bg-slate-400";
  }
}
