import type { Metadata } from "next";
import { ClerkProvider } from "@clerk/nextjs";
import Script from "next/script";
import "./globals.css";

export const metadata: Metadata = {
  title: "Metabolic Circuit Breaker",
  description: "Verified food purchases → dynamic insurance pricing.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <ClerkProvider>
      <html lang="en">
        <body>
          {children}
          <Script src="https://unpkg.com/knotapi-js@next" strategy="afterInteractive" />
        </body>
      </html>
    </ClerkProvider>
  );
}
