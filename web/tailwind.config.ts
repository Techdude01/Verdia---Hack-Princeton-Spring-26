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
      },
    },
  },
  plugins: [],
};

export default config;
