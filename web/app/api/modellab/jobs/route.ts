import { NextResponse } from "next/server";

import { JobsSchema } from "@/lib/modellab/contracts";
import { modellabGet } from "@/lib/modellab/proxy";

export const dynamic = "force-dynamic";

export function GET(request: Request): Promise<NextResponse> {
  return modellabGet(request, "/api/modellab/jobs?limit=50", JobsSchema);
}
