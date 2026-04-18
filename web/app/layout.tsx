import type { ReactNode } from "react";
import type { Metadata } from "next";
import { ClerkProvider } from "@clerk/nextjs";
import Script from "next/script";

import { Providers } from "@/components/providers";

import "./globals.css";

export const metadata: Metadata = {
  title: "Metabolic Circuit Breaker",
  description: "A healthcare-fintech dashboard linking food purchases, metabolic risk, and premium adjustments.",
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <ClerkProvider>
      <html lang="en">
        <body>
          <Providers>{children}</Providers>
          <Script src="https://unpkg.com/knotapi-js@next" strategy="afterInteractive" />
        </body>
      </html>
    </ClerkProvider>
  );
}
