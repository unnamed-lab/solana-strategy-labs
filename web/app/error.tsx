"use client";

import Link from "next/link";

import { Pip } from "@/components/brand/pip";

export default function RootError({ reset }: { error: Error & { digest?: string }; reset: () => void }): React.JSX.Element {
  return (
    <div className="mx-auto flex max-w-2xl px-4 py-14">
      <section className="flex w-full flex-col items-center rounded-card border border-line bg-surface px-6 py-10 text-center sm:px-12">
        <Pip pose="react" size={176} bob />
        <h1 className="mt-6 text-3xl font-semibold text-ink">Something went wrong</h1>
        <p role="alert" className="mt-3 max-w-md text-sm leading-6 text-muted">
          Stored strategies and runs are unchanged. Retry the page, or open the Lab while the problem is looked at.
        </p>
        <div className="mt-7 flex flex-wrap items-center justify-center gap-4">
          <button
            type="button"
            onClick={reset}
            className="min-h-11 rounded-input bg-accent px-4 text-sm font-semibold text-accent-ink"
          >
            Retry
          </button>
          <Link href="/lab" className="inline-flex min-h-11 items-center text-sm text-accent">
            Open the Lab
          </Link>
          <Link href="/" className="inline-flex min-h-11 items-center text-sm text-accent">
            Back to home
          </Link>
        </div>
      </section>
    </div>
  );
}
