import { backendProxy } from "@/lib/api/backend-proxy";
import { ForwardEventsResponseSchema } from "@/lib/contract/forward-paper";

export const dynamic = "force-dynamic";

type Context = { params: Promise<{ id: string }> };

export async function GET(request: Request, { params }: Context) {
  const { id } = await params;
  const incoming = new URL(request.url).searchParams;
  const query = new URLSearchParams();
  for (const key of ["after", "limit"]) {
    const value = incoming.get(key);
    if (value !== null) query.set(key, value);
  }
  const suffix = query.toString();
  return backendProxy(
    request,
    `/api/paper/forward-sessions/${encodeURIComponent(id)}/events${suffix ? `?${suffix}` : ""}`,
    { method: "GET", schema: ForwardEventsResponseSchema },
  );
}
