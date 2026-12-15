import Link from "next/link";

import { Pip } from "@/components/brand/pip";

export default function NotFound(): React.JSX.Element {
  return (
    <div className="mx-auto flex max-w-2xl px-4 py-14">
      <section className="flex w-full flex-col items-center rounded-card border border-line bg-surface px-6 py-10 text-center sm:px-12">
        <Pip pose="lean" size={176} bob />
        <h1 className="mt-6 text-3xl font-semibold text-ink">Page not found</h1>
        <p className="mt-3 max-w-md text-sm leading-6 text-muted">
          Pip looked through the Lab, the pools and the charts. This address is not one of them. It may have moved,
          or the link may be mistyped.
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
    </div>
  );
}
