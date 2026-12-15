import type { Metadata } from "next";
import Link from "next/link";

import { Pip } from "@/components/brand/pip";

import "./globals.css";

// Unmatched URLs only: this bypasses the root layout on purpose, so there is
// no app sidebar around the result. Matched routes that call notFound()
// still render app/not-found.tsx inside the shell.
export const metadata: Metadata = {
  title: "Page not found | Strategy Labs",
  description: "Pip looked through the Lab, the pools and the charts. This address is not one of them.",
};

export default function GlobalNotFound(): React.JSX.Element {
  return (
    <html lang="en-GB">
      <body className="bg-bg text-ink" style={{ fontFamily: "Geist, Arial, sans-serif" }}>
        <main className="mx-auto flex min-h-dvh max-w-2xl items-center px-4 py-14">
          <section className="flex w-full flex-col items-center rounded-card border border-line bg-surface px-6 py-10 text-center sm:px-12">
            <Pip pose="lean" size={176} bob />
            <h1 className="mt-6 text-3xl font-semibold">Page not found</h1>
            <p className="mt-3 max-w-md text-sm leading-6 text-muted">
              Pip looked through the Lab, the pools and the charts. This address is not one of them. It may have
              moved, or the link may be mistyped.
            </p>
            <div className="mt-7 flex flex-wrap items-center justify-center gap-4">
              <Link
                href="/lab"
                className="inline-flex min-h-11 items-center rounded-input bg-accent px-4 text-sm font-semibold text-accent-ink"
              >
                Open the Lab
              </Link>
              <Link href="/" className="inline-flex min-h-11 items-center text-sm text-accent">
                Back to home
              </Link>
            </div>
          </section>
        </main>
      </body>
    </html>
  );
}
