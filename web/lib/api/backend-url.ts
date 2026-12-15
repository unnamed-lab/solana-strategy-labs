import "server-only";

/**
 * The one place that decides where the Python backend lives.
 *
 * Hosted deployments set API_BASE_URL to the backend service URL (the
 * backend runs on Render, the web service on Vercel). BACKEND_URL wins when
 * a Vercel service binding injects it, but do not set that variable
 * yourself: an empty value would override API_BASE_URL. Local development
 * falls back to the loopback default, so `pnpm api` beside
 * `pnpm --dir web dev` works unchanged.
 */
export function backendBaseUrl(): string {
  return process.env.BACKEND_URL ?? process.env.API_BASE_URL ?? "http://127.0.0.1:8000";
}
