import "server-only";

/**
 * The one place that decides where the Python backend lives.
 *
 * On Vercel the web service reaches the backend through a service binding,
 * which Vercel injects as BACKEND_URL at runtime in functions only. Do not
 * set that variable yourself in the dashboard. Every other environment keeps
 * using API_BASE_URL, and local development falls back to the loopback
 * default, so `pnpm api` beside `pnpm --dir web dev` works unchanged.
 */
export function backendBaseUrl(): string {
  return process.env.BACKEND_URL ?? process.env.API_BASE_URL ?? "http://127.0.0.1:8000";
}
