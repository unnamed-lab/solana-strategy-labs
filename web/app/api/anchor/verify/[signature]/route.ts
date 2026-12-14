import { NextResponse } from "next/server";

import { backendProxy } from "@/lib/api/backend-proxy";
import { AnchorVerifyResponseSchema } from "@/lib/contract/api";
import { SolanaClusterSchema } from "@/lib/contract/primitives";

export const dynamic = "force-dynamic";

type Context = { params: Promise<{ signature: string }> };

export async function GET(request: Request, { params }: Context) {
  const { signature } = await params;
  if (!/^[1-9A-HJ-NP-Za-km-z]{32,128}$/.test(signature)) {
    return NextResponse.json(
      { error: { code: "invalid_signature", message: "That is not a Solana signature." } },
      { status: 422 },
    );
  }
  const cluster = SolanaClusterSchema.safeParse(
    new URL(request.url).searchParams.get("cluster") ?? "devnet",
  );
  const chosen = cluster.success ? cluster.data : "devnet";
  return backendProxy(request, `/api/anchor/verify/${signature}?cluster=${chosen}`, {
    method: "GET",
    schema: AnchorVerifyResponseSchema,
  });
}
