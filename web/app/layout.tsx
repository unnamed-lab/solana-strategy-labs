import type { Metadata } from "next";

import "./globals.css";

export const metadata: Metadata = {
  title: "Strategy Lab",
  description: "A simulation-only strategy lab for Solana DEX pools.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en-GB">
      <body>{children}</body>
    </html>
  );
}
