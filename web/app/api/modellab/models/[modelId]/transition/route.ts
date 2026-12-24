import { NextResponse } from "next/server";

import { strategyProxyRefusal } from "@/lib/api/strategy-proxy";
import { TransitionRequestSchema, TransitionResponseSchema } from "@/lib/modellab/contracts";
import { modellabPost } from "@/lib/modellab/proxy";

export const dynamic = "force-dynamic";

type Params = { params: Promise<{ modelId: string }> };

export async function POST(request: Request, context: Params): Promise<NextResponse> {
  const refusal = strategyProxyRefusal(request, true);
  if (refusal) return refusal;
  const body = TransitionRequestSchema.safeParse(await request.json().catch(() => null));
  if (!body.success) {
    return NextResponse.json(
      { error: { code: "invalid_transition", message: "Choose an action and give a reason of at most 500 characters." } },
      { status: 422 },
    );
  }
  const { modelId } = await context.params;
  return modellabPost(
    request,
    `/api/modellab/models/${encodeURIComponent(modelId)}/transition`,
    body.data,
    TransitionResponseSchema,
  );
}
