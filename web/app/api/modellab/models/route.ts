import { NextResponse } from "next/server";
import { z } from "zod";

import { ModelsSchema } from "@/lib/modellab/contracts";
import { modellabGet } from "@/lib/modellab/proxy";

export const dynamic = "force-dynamic";

const QuerySchema = z.object({ family: z.string().trim().min(1).max(80).default("signal-quality") });

export function GET(request: Request): Promise<NextResponse> {
  const parsed = QuerySchema.safeParse(Object.fromEntries(new URL(request.url).searchParams));
  if (!parsed.success) {
    return Promise.resolve(NextResponse.json(
      { error: { code: "bad_request", message: "Choose a valid model family." } },
      { status: 400 },
    ));
  }
  return modellabGet(request, `/api/modellab/models?family=${encodeURIComponent(parsed.data.family)}`, ModelsSchema);
}
