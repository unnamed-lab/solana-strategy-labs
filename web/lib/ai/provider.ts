/**
 * Browser-only AI provider client.
 *
 * Every call leaves the browser directly to the provider the user configured.
 * There is no server proxy, no shared key and no retry loop: one validated
 * request, one bounded response. The module must stay importable from a client
 * component, so it never imports a server-only module.
 */

export type ProviderFamily =
  | "openai"
  | "anthropic"
  | "gemini"
  | "openrouter"
  | "ollama"
  | "lmstudio"
  | "custom";

export type ChatRole = "user" | "assistant";

export interface ChatMessage {
  role: ChatRole;
  content: string;
}

export interface ProviderConfig {
  family: ProviderFamily;
  model: string;
  /**
   * Only meaningful for the local families and for a custom endpoint. Hosted
   * providers reject any value that differs from their fixed base URL.
   */
  baseUrl?: string;
}

export interface CompletionOptions {
  signal?: AbortSignal;
  /**
   * Accepted for call-site symmetry with a future streaming implementation.
   * This client is non-streaming, so the callback is never invoked and
   * `PROVIDER_STREAMING_SUPPORTED` stays false.
   */
  onText?: (chunk: string) => void;
}

export type ProviderErrorCode =
  | "invalid_config"
  | "invalid_input"
  | "request_too_large"
  | "response_too_large"
  | "invalid_response"
  | "auth"
  | "policy"
  | "rate_limit"
  | "request_rejected"
  | "provider_unavailable"
  | "timeout"
  | "aborted"
  | "network"
  | "http_status";

/**
 * Carries a stable code and a short, safe sentence. The message never contains
 * a provider response body, a provider error string, the API key or the prompt,
 * because those travel through unrelated origins and end up in the DOM.
 */
export class ProviderError extends Error {
  readonly code: ProviderErrorCode;

  constructor(code: ProviderErrorCode, message: string) {
    super(message);
    this.name = "ProviderError";
    this.code = code;
  }
}

export function providerCompatibilityNotice(baseUrl: string | undefined): string | null {
  if (!baseUrl) return null;
  try {
    if (new URL(baseUrl).hostname.toLowerCase() !== "api.xingchiapi.com") return null;
  } catch {
    return null;
  }
  return "Xingchi is not compatible with this browser-direct Copilot. Tests on 11 December found that Chat Completions was retired and Responses denied third-party clients. A new key or model does not resolve that restriction. Choose another provider or an authorised local server. No request was sent and browser protections were not bypassed.";
}

export const PROVIDER_REQUEST_TIMEOUT_MS = 60_000;
export const PROVIDER_MAX_REQUEST_BYTES = 131_072;
export const PROVIDER_MAX_RESPONSE_BYTES = 131_072;
export const PROVIDER_MAX_SYSTEM_CHARS = 96_000;

const MAX_MESSAGES = 200;
const MAX_MESSAGE_CHARS = 32_000;
const MAX_KEY_CHARS = 4_096;
const MAX_MODEL_CHARS = 200;
const MAX_URL_CHARS = 2_048;
const ANTHROPIC_VERSION = "2023-06-01";
const MAX_OUTPUT_TOKENS = 2_048;

export interface ProviderMetadata {
  family: ProviderFamily;
  label: string;
  /** Null only for `custom`, where the user must supply the endpoint. */
  defaultBaseUrl: string | null;
  local: boolean;
}

export const PROVIDER_METADATA: readonly ProviderMetadata[] = [
  { family: "openai", label: "OpenAI", defaultBaseUrl: "https://api.openai.com/v1", local: false },
  { family: "anthropic", label: "Anthropic", defaultBaseUrl: "https://api.anthropic.com/v1", local: false },
  {
    family: "gemini",
    label: "Google Gemini",
    defaultBaseUrl: "https://generativelanguage.googleapis.com/v1beta",
    local: false,
  },
  { family: "openrouter", label: "OpenRouter", defaultBaseUrl: "https://openrouter.ai/api/v1", local: false },
  { family: "ollama", label: "Ollama", defaultBaseUrl: "http://127.0.0.1:11434", local: true },
  { family: "lmstudio", label: "LM Studio", defaultBaseUrl: "http://127.0.0.1:1234/v1", local: true },
  { family: "custom", label: "Custom OpenAI-compatible", defaultBaseUrl: null, local: false },
];

/**
 * The truth for the whole AI settings screen: this client does not stream.
 */
export const PROVIDER_STREAMING_SUPPORTED = false;

function metadataFor(family: ProviderFamily): ProviderMetadata {
  const found = PROVIDER_METADATA.find((entry) => entry.family === family);
  if (!found) throw new ProviderError("invalid_config", "That provider family is not supported.");
  return found;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isProviderFamily(value: string): value is ProviderFamily {
  return PROVIDER_METADATA.some((entry) => entry.family === value);
}

function isAbortSignal(value: unknown): value is AbortSignal {
  if (!isRecord(value)) return false;
  return typeof value.aborted === "boolean" && typeof value.addEventListener === "function";
}

function readBoundedString(value: unknown, field: string, max: number): string {
  if (typeof value !== "string") {
    throw new ProviderError("invalid_config", `The ${field} must be text.`);
  }
  const trimmed = value.trim();
  if (!trimmed) {
    throw new ProviderError("invalid_config", `The ${field} must not be empty.`);
  }
  if (trimmed.length > max) {
    throw new ProviderError("invalid_config", `The ${field} is too long.`);
  }
  return trimmed;
}

const MODEL_PATTERN = /^[A-Za-z0-9._:@/+-]+$/;
const GEMINI_MODEL_PATTERN = /^[A-Za-z0-9._-]+$/;

function readModel(family: ProviderFamily, value: unknown): string {
  const model = readBoundedString(value, "model", MAX_MODEL_CHARS);
  const pattern = family === "gemini" ? GEMINI_MODEL_PATTERN : MODEL_PATTERN;
  if (!pattern.test(model)) {
    throw new ProviderError("invalid_config", "The model name contains unsupported characters.");
  }
  return model;
}

function appOrigin(): string | null {
  const location: unknown = Reflect.get(globalThis, "location");
  if (!isRecord(location)) return null;
  const origin = Reflect.get(location, "origin");
  return typeof origin === "string" && origin ? origin : null;
}

function parseBaseUrl(raw: string): URL {
  if (raw.length > MAX_URL_CHARS) {
    throw new ProviderError("invalid_config", "The base URL is too long.");
  }
  let parsed: URL;
  try {
    parsed = new URL(raw);
  } catch {
    throw new ProviderError("invalid_config", "The base URL is not a valid address.");
  }
  return parsed;
}

function assertEndpointShape(parsed: URL): void {
  if (parsed.username || parsed.password) {
    throw new ProviderError("invalid_config", "The base URL must not contain credentials.");
  }
  if (parsed.search || parsed.hash) {
    throw new ProviderError("invalid_config", "The base URL must not contain a query or a fragment.");
  }
  const origin = appOrigin();
  if (origin && parsed.origin === origin) {
    throw new ProviderError("invalid_config", "The base URL must not point at this application.");
  }
}

const LOOPBACK_HOSTS = new Set(["127.0.0.1", "[::1]", "::1", "localhost"]);

function isLoopback(hostname: string): boolean {
  return LOOPBACK_HOSTS.has(hostname.toLowerCase());
}

function knownBaseUrl(meta: ProviderMetadata): string {
  if (!meta.defaultBaseUrl) {
    throw new ProviderError("invalid_config", "This provider has no endpoint.");
  }
  return meta.defaultBaseUrl;
}

function resolveBaseUrl(family: ProviderFamily, value: unknown): string {
  const meta = metadataFor(family);
  if (value !== undefined && typeof value !== "string") {
    throw new ProviderError("invalid_config", "The base URL must be text.");
  }
  const raw = typeof value === "string" ? value.trim() : "";

  if (!meta.local && family !== "custom") {
    const fixed = knownBaseUrl(meta);
    if (!raw) return fixed;
    const parsed = parseBaseUrl(raw);
    assertEndpointShape(parsed);
    if (parsed.protocol !== "https:" || stripTrailingSlash(parsed.toString()) !== fixed) {
      throw new ProviderError("invalid_config", "This provider uses a fixed endpoint.");
    }
    return fixed;
  }

  if (!raw) {
    if (!meta.defaultBaseUrl) {
      throw new ProviderError("invalid_config", "A base URL is required for a custom endpoint.");
    }
    return meta.defaultBaseUrl;
  }

  const parsed = parseBaseUrl(raw);
  assertEndpointShape(parsed);

  if (parsed.protocol === "https:") {
    return stripTrailingSlash(parsed.toString());
  }

  if (parsed.protocol === "http:" && meta.local && isLoopback(parsed.hostname)) {
    return stripTrailingSlash(parsed.toString());
  }

  throw new ProviderError(
    "invalid_config",
    meta.local
      ? "Local providers must use https or a loopback http address."
      : "A custom endpoint must use https.",
  );
}

function stripTrailingSlash(value: string): string {
  return value.replace(/\/+$/, "");
}

/**
 * Validates untrusted settings (form input, vault contents, fixtures) and
 * returns the normalised config. No API key is accepted here, and unknown
 * fields are refused so a key cannot be smuggled in beside the config.
 */
export function validateProviderConfig(input: unknown): ProviderConfig {
  if (!isRecord(input)) {
    throw new ProviderError("invalid_config", "Provider settings must be an object.");
  }

  const allowed = new Set(["family", "model", "baseUrl"]);
  for (const key of Object.keys(input)) {
    if (!allowed.has(key)) {
      throw new ProviderError("invalid_config", "Unknown provider setting. Use only family, model and baseUrl.");
    }
  }

  const familyValue = input.family;
  if (typeof familyValue !== "string" || !isProviderFamily(familyValue)) {
    throw new ProviderError("invalid_config", "Choose a supported provider family.");
  }

  const model = readModel(familyValue, input.model);
  const baseUrl = resolveBaseUrl(familyValue, input.baseUrl);

  return { family: familyValue, model, baseUrl };
}

function validateKey(family: ProviderFamily, value: unknown): string {
  const required = !metadataFor(family).local;
  if (value === undefined || value === null) {
    if (!required) return "";
    throw new ProviderError("invalid_input", "An API key is required for this provider.");
  }
  if (typeof value !== "string") {
    throw new ProviderError("invalid_input", "The API key must be text.");
  }
  const trimmed = value.trim();
  if (!trimmed) {
    if (!required) return "";
    throw new ProviderError("invalid_input", "An API key is required for this provider.");
  }
  if (trimmed.length > MAX_KEY_CHARS) {
    throw new ProviderError("invalid_input", "The API key is too long.");
  }
  if (!/^[\x21-\x7e]+$/.test(trimmed)) {
    throw new ProviderError("invalid_input", "The API key contains unsupported whitespace or characters. Paste only the provider key.");
  }
  return trimmed;
}

function validateMessages(value: unknown): ChatMessage[] {
  if (!Array.isArray(value)) {
    throw new ProviderError("invalid_input", "Messages must be a list.");
  }
  if (value.length === 0) {
    throw new ProviderError("invalid_input", "At least one message is required.");
  }
  if (value.length > MAX_MESSAGES) {
    throw new ProviderError("invalid_input", "Too many messages were supplied.");
  }
  return value.map((entry, index) => {
    if (!isRecord(entry)) {
      throw new ProviderError("invalid_input", `Message ${index + 1} is not valid.`);
    }
    const role = entry.role;
    if (role !== "user" && role !== "assistant") {
      throw new ProviderError("invalid_input", `Message ${index + 1} has an unsupported role.`);
    }
    const content = entry.content;
    if (typeof content !== "string" || !content.trim()) {
      throw new ProviderError("invalid_input", `Message ${index + 1} has no content.`);
    }
    if (content.length > MAX_MESSAGE_CHARS) {
      throw new ProviderError("invalid_input", `Message ${index + 1} is too long.`);
    }
    return { role, content };
  });
}

function validateSystem(value: unknown): string {
  if (value === undefined || value === null) return "";
  if (typeof value !== "string") {
    throw new ProviderError("invalid_input", "The system prompt must be text.");
  }
  const trimmed = value.trim();
  if (trimmed.length > PROVIDER_MAX_SYSTEM_CHARS) {
    throw new ProviderError("invalid_input", "The system prompt is too long.");
  }
  return trimmed;
}

interface PreparedRequest {
  url: string;
  headers: Headers;
  body: string;
}

function jsonHeaders(extra: Record<string, string>): Headers {
  const headers = new Headers({
    "content-type": "application/json",
    accept: "application/json",
  });
  for (const [name, value] of Object.entries(extra)) headers.set(name, value);
  return headers;
}

function chatTurns(messages: ChatMessage[]): Array<{ role: ChatRole; content: string }> {
  return messages.map((message) => ({ role: message.role, content: message.content }));
}

function prepareRequest(
  config: ProviderConfig,
  key: string,
  system: string,
  messages: ChatMessage[],
): PreparedRequest {
  const base = stripTrailingSlash(config.baseUrl ?? metadataFor(config.family).defaultBaseUrl ?? "");

  switch (config.family) {
    case "anthropic": {
      const body = {
        model: config.model,
        max_tokens: MAX_OUTPUT_TOKENS,
        ...(system ? { system } : {}),
        messages: chatTurns(messages),
      };
      return {
        url: `${base}/messages`,
        headers: jsonHeaders({
          "x-api-key": key,
          "anthropic-version": ANTHROPIC_VERSION,
          "anthropic-dangerous-direct-browser-access": "true",
        }),
        body: JSON.stringify(body),
      };
    }
    case "gemini": {
      const body = {
        ...(system ? { systemInstruction: { parts: [{ text: system }] } } : {}),
        contents: messages.map((message) => ({
          role: message.role === "assistant" ? "model" : "user",
          parts: [{ text: message.content }],
        })),
        generationConfig: { maxOutputTokens: MAX_OUTPUT_TOKENS },
      };
      return {
        url: `${base}/models/${config.model}:generateContent`,
        headers: jsonHeaders({ "x-goog-api-key": key }),
        body: JSON.stringify(body),
      };
    }
    case "ollama": {
      const body = {
        model: config.model,
        stream: false,
        messages: [...(system ? [{ role: "system", content: system }] : []), ...chatTurns(messages)],
        options: { num_predict: MAX_OUTPUT_TOKENS },
      };
      return {
        url: `${base}/api/chat`,
        headers: jsonHeaders({}),
        body: JSON.stringify(body),
      };
    }
    case "openai":
    case "openrouter":
    case "lmstudio":
    case "custom": {
      const body = {
        model: config.model,
        messages: [...(system ? [{ role: "system", content: system }] : []), ...chatTurns(messages)],
        stream: false,
        ...(config.family === "openai" ? { max_completion_tokens: MAX_OUTPUT_TOKENS } : { max_tokens: MAX_OUTPUT_TOKENS }),
      };
      return {
        url: `${base}/chat/completions`,
        headers: jsonHeaders(key ? { authorization: `Bearer ${key}` } : {}),
        body: JSON.stringify(body),
      };
    }
  }
}

function encodeBodySize(body: string): number {
  return new TextEncoder().encode(body).byteLength;
}

function statusError(status: number): ProviderError {
  if (status === 401) {
    return new ProviderError("auth", "The provider rejected the API key.");
  }
  if (status === 403) {
    return new ProviderError("request_rejected", "The provider denied access. Check account permissions and third-party client policy. This does not establish whether the key or model is valid.");
  }
  if (status === 429) {
    return new ProviderError("rate_limit", "The provider is rate limiting this key. Wait before retrying; no automatic retry was made.");
  }
  if (status === 400 || status === 404 || status === 422) {
    return new ProviderError("request_rejected", "The provider rejected the request. Check the model identifier and endpoint, then retry.");
  }
  if (status === 408 || status === 504) {
    return new ProviderError("timeout", "The provider timed out.");
  }
  if (status >= 500) {
    return new ProviderError("provider_unavailable", "The provider is unavailable.");
  }
  return new ProviderError("http_status", `The provider answered with status ${status}.`);
}

function transportError(timedOut: boolean, callerSignal: AbortSignal | undefined): ProviderError {
  if (timedOut) {
    return new ProviderError("timeout", "The provider did not answer within 60 seconds.");
  }
  if (callerSignal?.aborted) {
    return new ProviderError("aborted", "The request was cancelled.");
  }
  return new ProviderError("network", "The provider could not be reached. Check the endpoint, network and provider CORS permission for this app origin. Browser protections were not bypassed.");
}

async function readBoundedBody(response: Response): Promise<string> {
  const declared = response.headers.get("content-length");
  if (declared) {
    const size = Number(declared);
    if (Number.isFinite(size) && size > PROVIDER_MAX_RESPONSE_BYTES) {
      throw new ProviderError("response_too_large", "The provider response was too large.");
    }
  }

  const stream = response.body;
  if (!stream) return "";

  const reader = stream.getReader();
  const decoder = new TextDecoder();
  let received = 0;
  let text = "";

  try {
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      if (!value) continue;
      received += value.byteLength;
      if (received > PROVIDER_MAX_RESPONSE_BYTES) {
        await reader.cancel().catch(() => undefined);
        throw new ProviderError("response_too_large", "The provider response was too large.");
      }
      text += decoder.decode(value, { stream: true });
    }
  } finally {
    try {
      reader.releaseLock();
    } catch {
      // The stream is already gone after cancel or a transport failure.
    }
  }

  return text + decoder.decode();
}

function textFromOpenAI(payload: unknown): string | null {
  if (!isRecord(payload)) return null;
  const choices = payload.choices;
  if (!Array.isArray(choices) || choices.length === 0) return null;
  const first = choices[0];
  if (!isRecord(first)) return null;
  const message = first.message;
  if (!isRecord(message)) return null;
  const content = message.content;
  if (typeof content === "string") return content;
  if (!Array.isArray(content)) return null;
  return content
    .map((part) => (isRecord(part) && typeof part.text === "string" ? part.text : ""))
    .join("");
}

function textFromAnthropic(payload: unknown): string | null {
  if (!isRecord(payload)) return null;
  const blocks = payload.content;
  if (!Array.isArray(blocks)) return null;
  return blocks
    .map((block) => {
      if (!isRecord(block)) return "";
      if (block.type !== "text") return "";
      return typeof block.text === "string" ? block.text : "";
    })
    .join("");
}

function textFromGemini(payload: unknown): string | null {
  if (!isRecord(payload)) return null;
  const candidates = payload.candidates;
  if (!Array.isArray(candidates) || candidates.length === 0) return null;
  const first = candidates[0];
  if (!isRecord(first)) return null;
  const content = first.content;
  if (!isRecord(content)) return null;
  const parts = content.parts;
  if (!Array.isArray(parts)) return null;
  return parts
    .map((part) => {
      if (!isRecord(part)) return "";
      if (part.thought === true) return "";
      return typeof part.text === "string" ? part.text : "";
    })
    .join("");
}

function textFromOllama(payload: unknown): string | null {
  if (!isRecord(payload)) return null;
  const message = payload.message;
  if (!isRecord(message)) return null;
  const content = message.content;
  return typeof content === "string" ? content : null;
}

function extractText(family: ProviderFamily, payload: unknown): string {
  const text =
    family === "anthropic"
      ? textFromAnthropic(payload)
      : family === "gemini"
        ? textFromGemini(payload)
        : family === "ollama"
          ? textFromOllama(payload)
          : textFromOpenAI(payload);

  if (text === null || !text.trim()) {
    throw new ProviderError("invalid_response", "The provider returned no text.");
  }
  return text;
}

/**
 * Sends one non-streaming completion and returns the assistant text.
 *
 * Inputs are typed as `unknown` because they cross a form, a vault record and a
 * fixture boundary; everything is validated before the request is built.
 */
export async function requestCompletion(
  config: unknown,
  key: unknown,
  system: unknown,
  messages: unknown,
  options: CompletionOptions = {},
): Promise<string> {
  if (!isRecord(options)) {
    throw new ProviderError("invalid_input", "Request options must be an object.");
  }
  const callerSignal = options.signal;
  if (callerSignal !== undefined && !isAbortSignal(callerSignal)) {
    throw new ProviderError("invalid_input", "The cancellation signal is not valid.");
  }
  if (callerSignal?.aborted) {
    throw new ProviderError("aborted", "The request was cancelled.");
  }

  const validated = validateProviderConfig(config);
  const incompatibility = providerCompatibilityNotice(validated.baseUrl);
  if (incompatibility) throw new ProviderError("policy", incompatibility);
  const apiKey = validateKey(validated.family, key);
  const systemPrompt = validateSystem(system);
  const chat = validateMessages(messages);
  const prepared = prepareRequest(validated, apiKey, systemPrompt, chat);

  const size = encodeBodySize(prepared.body);
  if (size > PROVIDER_MAX_REQUEST_BYTES) {
    throw new ProviderError("request_too_large", "The request was too large to send.");
  }

  const controller = new AbortController();
  let timedOut = false;
  const abortFromCaller = () => controller.abort();
  callerSignal?.addEventListener("abort", abortFromCaller, { once: true });
  const timer = setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, PROVIDER_REQUEST_TIMEOUT_MS);

  try {
    let response: Response;
    try {
      response = await fetch(prepared.url, {
        method: "POST",
        headers: prepared.headers,
        body: prepared.body,
        signal: controller.signal,
        credentials: "omit",
        cache: "no-store",
        redirect: "error",
        referrerPolicy: "no-referrer",
      });
    } catch {
      throw transportError(timedOut, callerSignal);
    }

    if (!response.ok) {
      await response.body?.cancel().catch(() => undefined);
      throw statusError(response.status);
    }

    let raw: string;
    try {
      raw = await readBoundedBody(response);
    } catch (error) {
      if (error instanceof ProviderError) throw error;
      throw transportError(timedOut, callerSignal);
    }

    let payload: unknown;
    try {
      payload = JSON.parse(raw);
    } catch {
      throw new ProviderError("invalid_response", "The provider returned an unreadable response.");
    }

    return extractText(validated.family, payload);
  } finally {
    clearTimeout(timer);
    callerSignal?.removeEventListener("abort", abortFromCaller);
  }
}

export const CONNECTION_PROBE_SYSTEM = "You are a connectivity probe. Reply with one short sentence.";
export const CONNECTION_PROBE_USER = "Reply with OK.";

/**
 * A read-only check that the stored settings work. It runs the real completion
 * path with a tiny prompt, so a success here proves the key and endpoint that a
 * later request will use. It never writes anything and never falls back to a
 * server route.
 */
export async function testProviderConnection(
  config: unknown,
  key: unknown,
  options: CompletionOptions = {},
): Promise<string> {
  return requestCompletion(
    config,
    key,
    CONNECTION_PROBE_SYSTEM,
    [{ role: "user", content: CONNECTION_PROBE_USER }],
    options,
  );
}
