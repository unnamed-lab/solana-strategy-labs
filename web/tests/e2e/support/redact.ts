const SECRET = /(?:authorization|cookie|csrf|nonce|password|secret|token|api[-_]?key|signature)/i;

export function safeUrl(value: string): string {
  try {
    const url = new URL(value);
    url.username = ""; url.password = ""; url.hash = "";
    for (const key of [...url.searchParams.keys()]) url.searchParams.set(key, "[redacted]");
    return url.toString();
  } catch { return "[unparseable URL]"; }
}

export function redact(value: string): string {
  return value
    .replace(/https?:\/\/[^\s<>"')]+/g, (url) => safeUrl(url))
    .replace(/((?:authorization|cookie|set-cookie|[\w-]*csrf[\w-]*|nonce|password|secret|[\w-]*token|[\w_-]*api[_-]?key|signature)["']?\s*[:=]\s*)[^\s,;]+/gi, "$1[redacted]")
    .replace(/\b(?:Bearer|Basic)\s+[^\s,;]+/gi, "[redacted authorisation]")
    .replace(/\beyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\b/g, "[redacted JWT]")
    .replace(/[A-Z]:\\Users\\[^\s"<>]+/gi, "[local path]");
}

export function redactObject(value: unknown): unknown {
  if (typeof value === "string") return redact(value);
  if (Array.isArray(value)) return value.map(redactObject);
  if (value && typeof value === "object") return Object.fromEntries(Object.entries(value).map(([key, item]) => [key, SECRET.test(key) ? "[redacted]" : redactObject(item)]));
  return value;
}
