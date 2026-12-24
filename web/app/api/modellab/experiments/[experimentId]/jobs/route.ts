import { NextResponse } from "next/server";

import { strategyProxyRefusal } from "@/lib/api/strategy-proxy";
import { EnqueueRequestSchema, EnqueueResponseSchema } from "@/lib/modellab/contracts";
import { modellabPost } from "@/lib/modellab/proxy";

export const dynamic = "force-dynamic";

type Params = { params: Promise<{ experimentId: string }> };

export async function POST(request: Request, context: Params): Promise<NextResponse> {
  const refusal = strategyProxyRefusal(request, true);
  if (refusal) return refusal;
  const body = EnqueueRequestSchema.safeParse(await request.json().catch(() => null));
  if (!body.success) {
    return NextResponse.json(
      { error: { code: "invalid_job", message: "Training job details were not readable. Retry." } },
      { status: 422 },
    );
  }
  const { experimentId } = await context.params;
  return modellabPost(
    request,
    `/api/modellab/experiments/${encodeURIComponent(experimentId)}/jobs`,
    body.data,
    EnqueueResponseSchema,
  );
}
