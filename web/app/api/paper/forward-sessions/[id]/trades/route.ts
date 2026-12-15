import { backendProxy } from "@/lib/api/backend-proxy";
import { ForwardTradesResponseSchema } from "@/lib/contract/forward-paper";

export const dynamic = "force-dynamic";

type Context = { params: Promise<{ id: string }> };

export async function GET(request: Request, { params }: Context) {
  const { id } = await params;
  return backendProxy(request, `/api/paper/forward-sessions/${encodeURIComponent(id)}/trades`, {
    method: "GET",
    schema: ForwardTradesResponseSchema,
  });
}
