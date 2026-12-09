import Link from "next/link";
import { notFound } from "next/navigation";

import { PageHeader } from "@/components/shell/page-header";
import { ReplayLoader } from "@/components/replay/replay-loader";
import { ApiClientError } from "@/lib/api/client";
import { readReplayAccess, replaySessionCookie } from "@/lib/replay/server";

export const dynamic = "force-dynamic";
export const metadata = { title: "Historical replay" };

const REASONS: Record<string, string> = {
  notRecorded: "This run predates replay recording. Its saved result is intact, but the original stop history and decision evidence were not recorded.",
  missingCandles: "Some original candles are missing. Replay will not substitute a newer dataset.",
  candleMismatch: "The cached candles do not match the original run. Replay is unavailable rather than showing a different experiment.",
  engineUnsupported: "The original engine build is not available for verified trace reconstruction.",
  tooLarge: "This trace exceeds the supported replay delivery limit. The stored result is unchanged.",
};

export default async function ReplayPage({ params }: { params: Promise<{ id: string }> }): Promise<React.JSX.Element> {
  const { id } = await params;
  let descriptor;
  let auth;
  try {
    ({ descriptor, auth } = await readReplayAccess(id, await replaySessionCookie()));
  } catch (error) {
    if (error instanceof ApiClientError && error.status === 404) notFound();
    return <div className="space-y-4"><PageHeader title="Historical replay" subtitle="Recorded simulation, not a live market feed" /><section className="rounded-card border border-line bg-surface p-6"><h2 className="text-lg font-medium text-ink">Replay unavailable</h2><p className="mt-3 max-w-prose text-sm leading-6 text-muted">{error instanceof ApiClientError && [401, 403].includes(error.status) ? "Sign in with the wallet that owns this run. Only explicitly published demo replays are public." : "The stored trace could not be read. Retry later, or return to the run. No result has been changed."}</p><Link href="/runs" className="mt-4 inline-flex min-h-11 items-center text-sm text-accent">Back to runs</Link></section></div>;
  }
  return (
    <div className="space-y-4">
      {descriptor.status === "ready" ? <ReplayLoader key={`${descriptor.artifact_hash}:${auth.binding ?? "public"}`} descriptor={descriptor} auth={auth} /> : <><PageHeader title="Historical replay" subtitle="Recorded simulation, not a live market feed" actions={<Link href="/runs" className="inline-flex min-h-11 items-center rounded-input border border-line-strong px-3 text-xs text-ink hover:bg-surface-2">Back to Runs</Link>} /><section className="rounded-card border border-line bg-surface p-6"><h2 className="text-lg font-medium text-ink">Replay not recorded for this run</h2><p className="mt-3 max-w-prose text-sm leading-6 text-muted">{REASONS[descriptor.reason ?? "notRecorded"] ?? "The recorded evidence is insufficient for an accurate replay. The saved result remains unchanged."}</p><div className="mt-4 flex flex-wrap gap-4"><Link href="/runs" className="inline-flex min-h-11 items-center text-sm text-accent">Back to runs</Link><Link href="/runs/run-replay-spot/replay" className="inline-flex min-h-11 items-center text-sm text-accent">Open a labelled synthetic replay</Link></div></section></>}
    </div>
  );
}
