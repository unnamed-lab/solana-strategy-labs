import { NextResponse } from "next/server";
import { z } from "zod";

import { backendBaseUrl } from "@/lib/api/backend-url";
import { DetectionSettingsSchema, SyntheticConfigSchema, SyntheticExperimentSchema } from "@/lib/contract/synthetic";

export const dynamic = "force-dynamic";
const RequestSchema = z.object({config:SyntheticConfigSchema,detect:z.boolean(),audit:z.boolean(),
  formation_config:DetectionSettingsSchema.optional(),
  derived_timeframe:z.enum(["1m","5m","15m","1h","4h","1d"]).nullable()}).strict();
const MAX_BODY_BYTES = 4096;

async function readConfiguration(request: Request): Promise<string | null> {
  if (Number(request.headers.get("content-length")) > MAX_BODY_BYTES) return null;
  const reader = request.body?.getReader();
  if (!reader) return "";
  const decoder = new TextDecoder();
  let size = 0;
  let body = "";
  try {
    while (true) {
      const { value, done } = await reader.read();
      if (done) return body + decoder.decode();
      size += value.byteLength;
      if (size > MAX_BODY_BYTES) {
        await reader.cancel();
        return null;
      }
      body += decoder.decode(value, { stream: true });
    }
  } finally {
    reader.releaseLock();
  }
}

export async function POST(request: Request): Promise<NextResponse> {
  const origin = request.headers.get("origin");
  if (origin !== new URL(request.url).origin) return NextResponse.json({error:"Use the same-origin Synthetic Market Lab."},{status:403});
  let parsed: z.infer<typeof RequestSchema>;
  try {
    const raw = await readConfiguration(request);
    if (raw === null) return NextResponse.json({error:"Generation configuration is too large."},{status:413});
    parsed = RequestSchema.parse(JSON.parse(raw));
  }
  catch { return NextResponse.json({error:"Check the generation fields and try again."},{status:422}); }
  try {
    const response = await fetch(`${backendBaseUrl()}/api/synthetic/experiment`,{
      method:"POST",headers:{"content-type":"application/json"},body:JSON.stringify(parsed),cache:"no-store",
      signal:AbortSignal.any([request.signal, AbortSignal.timeout(90_000)]),
    });
    const body: unknown = await response.json();
    if (!response.ok) {
      const error=z.object({error:z.object({message:z.string()})}).safeParse(body);
      const retryAfter = response.headers.get("retry-after");
      return NextResponse.json({error:error.success?error.data.error.message:"Synthetic processing failed. Retry later."},
        {status:response.status, headers:retryAfter && /^\d+$/.test(retryAfter) ? {"Retry-After":retryAfter} : {}});
    }
    const result=SyntheticExperimentSchema.safeParse(body);
    if (!result.success) return NextResponse.json({error:"Synthetic response failed contract validation. No benchmark is shown."},{status:502});
    return NextResponse.json(result.data);
  } catch {
    return NextResponse.json({error:"Synthetic processing is unavailable. Your configuration has been kept."},{status:503});
  }
}
