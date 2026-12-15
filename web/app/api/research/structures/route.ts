import { z } from "zod";

import { backendBaseUrl } from "@/lib/api/backend-url";
import { DetectionSettingsSchema, FormationResultSchema } from "@/lib/contract/synthetic";

const LIMIT = 6 * 1024 * 1024;
const price = z.number().positive().finite();
const RequestSchema = z.strictObject({
  seconds: z.literal([60, 300, 900, 3600, 14400, 43200, 86400]),
  config: DetectionSettingsSchema,
  candles: z.array(z.tuple([z.number().int().nonnegative(), price, price, price, price, z.number().nonnegative().finite()])).min(1).max(50_000),
});

export async function POST(request: Request): Promise<Response> {
  if (request.headers.get("origin") !== new URL(request.url).origin) return Response.json({ error: "Open the chart in Strategy Lab." }, { status: 403 });
  const reader = request.body?.getReader();
  const tooLarge = () => Response.json({ error: "Use a shorter chart interval or fewer candles." }, { status: 413 });
  if (Number(request.headers.get("content-length")) > LIMIT) return tooLarge();
  let input: z.infer<typeof RequestSchema>;
  try {
    const decoder = new TextDecoder();
    let bytes = 0, raw = "";
    while (reader) {
      const { done, value } = await reader.read();
      if (done) break;
      bytes += value.length;
      if (bytes > LIMIT) { await reader.cancel(); return tooLarge(); }
      raw += decoder.decode(value, { stream: true });
    }
    input = RequestSchema.parse(JSON.parse(raw + decoder.decode()));
  } catch {
    return Response.json({ error: "Check the timeframe, OHLCV and detection thresholds." }, { status: 422 });
  } finally { reader?.releaseLock(); }
  try {
    const response = await fetch(`${backendBaseUrl()}/api/research/structures`, {
      method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify(input), cache: "no-store",
      signal: AbortSignal.any([request.signal, AbortSignal.timeout(90_000)]),
    });
    if (!response.ok) return Response.json({ error: response.status === 429 ? "Analysis limit reached. Retry in a minute."
      : response.status === 422 ? "Check candle order, duplicate timestamps and interval alignment." : "Analysis failed. Retry later." }, { status: response.status });
    const result = FormationResultSchema.safeParse(await response.json());
    if (!result.success || result.data.processed !== input.candles.length || result.data.events.some(e =>
      input.candles[e.candle_index]?.[0] !== e.candle_ts || e.known_at_ts !== e.candle_ts + input.seconds)) {
      return Response.json({ error: "Analysis did not match this series. Reload the chart." }, { status: 502 });
    }
    return Response.json(result.data, { headers: { "Cache-Control": "no-store" } });
  } catch { return Response.json({ error: "Market analysis unavailable. Retry later." }, { status: 503 }); }
}
