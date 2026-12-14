import { backendProxy } from "@/lib/api/backend-proxy";
import { strategyProxyRefusal } from "@/lib/api/strategy-proxy";
import { ForwardSessionDocumentSchema } from "@/lib/contract/forward-paper";

export const dynamic = "force-dynamic";

type Context = { params: Promise<{ id: string }> };

export async function POST(request: Request, { params }: Context) {
  const refusal = strategyProxyRefusal(request, true);
  if (refusal !== null) return refusal;
  const { id } = await params;
  return backendProxy(request, `/api/paper/forward-sessions/${encodeURIComponent(id)}/advance`, {
    method: "POST",
    body: "{}",
    schema: ForwardSessionDocumentSchema,
  });
}
