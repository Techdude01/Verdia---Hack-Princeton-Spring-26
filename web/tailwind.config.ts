import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}", "./lib/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        canvas: "var(--color-void)",
        surface: "var(--color-surface)",
        raised: "var(--color-surface-raised)",
        border: "var(--color-border)",
        "border-strong": "var(--color-border-strong)",
        ink: "var(--color-ink)",
        "ink-soft": "var(--color-ink-soft)",
        "ink-muted": "var(--color-ink-muted)",
        accent: {
          DEFAULT: "var(--accent-primary)",
          secondary: "var(--accent-secondary)",
          tertiary: "var(--accent-tertiary)",
          glow: "var(--accent-glow)",
        },
        risk: {
          low: "var(--risk-low)",
          "low-bg": "var(--risk-low-bg)",
          "low-glow": "var(--risk-low-glow)",
          medium: "var(--risk-med)",
          "medium-bg": "var(--risk-med-bg)",
          "medium-glow": "var(--risk-med-glow)",
          high: "var(--risk-high)",
          "high-bg": "var(--risk-high-bg)",
          "high-glow": "var(--risk-high-glow)",
        },
      },
      fontFamily: {
        display: "var(--font-display)",
        body: "var(--font-body)",
        mono: "var(--font-mono)",
        editorial: "var(--font-editorial)",
      },
      boxShadow: {
        card: "var(--shadow-card)",
        glow: "var(--shadow-glow)",
        elevated: "var(--shadow-elevated)",
      },
      backgroundImage: {
        "gradient-primary": "var(--gradient-primary)",
        "gradient-vibrant": "var(--gradient-vibrant)",
        "gradient-success": "var(--gradient-success)",
        "gradient-warning": "var(--gradient-warning)",
        "gradient-danger": "var(--gradient-danger)",
      },
      borderRadius: {
        structural: "var(--radius-structural)",
      },
      maxWidth: {
        content: "var(--content-max-width)",
      },
      spacing: {
        gutter: "var(--content-margin)",
      },
    },
  },
  plugins: [],
};

export default config;
