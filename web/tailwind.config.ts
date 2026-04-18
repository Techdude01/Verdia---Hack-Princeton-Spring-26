import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./app/**/*.{ts,tsx}",
    "./components/**/*.{ts,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        band: {
          normal: "#16a34a",
          prediabetic: "#f59e0b",
          diabetic: "#dc2626",
        },
        electric: {
          DEFAULT: "#00ff88",
          hover: "#00dd77",
          dim: "#00cc66",
          glow: "rgba(0, 255, 136, 0.4)",
        },
        navy: {
          bg: "#0a0f1e",
          secondary: "#0d1321",
          panel: "#0f172a",
          border: "rgba(0, 255, 136, 0.15)",
        },
      },
      backdropBlur: {
        xs: "2px",
      },
      boxShadow: {
        glow: "0 0 30px rgba(0, 255, 136, 0.3)",
        "glow-lg": "0 0 50px rgba(0, 255, 136, 0.4)",
        card: "0 4px 20px rgba(0, 0, 0, 0.3)",
        elevated: "0 10px 40px rgba(0, 0, 0, 0.4)",
      },
      animation: {
        pulse: "pulse 2s cubic-bezier(0.4, 0, 0.6, 1) infinite",
        "pulse-slow": "pulse 3s cubic-bezier(0.4, 0, 0.6, 1) infinite",
      },
    },
  },
  plugins: [],
};

export default config;
