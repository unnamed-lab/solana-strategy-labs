import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import {
  CONNECTION_PROBE_USER,
  PROVIDER_MAX_REQUEST_BYTES,
  PROVIDER_MAX_RESPONSE_BYTES,
  PROVIDER_MAX_SYSTEM_CHARS,
  PROVIDER_METADATA,
  PROVIDER_REQUEST_TIMEOUT_MS,
  PROVIDER_STREAMING_SUPPORTED,
  ProviderError,
  requestCompletion,
  testProviderConnection,
  validateProviderConfig,
} from "@/lib/ai/provider";
import { contextJSON, specificationPrompt } from "@/lib/ai/prompts";

type FetchMock = ReturnType<typeof vi.fn<(input: RequestInfo | URL, init?: RequestInit) => Promise<Response>>>;

const API_KEY = "test-key";

function mockFetch(handler: (input: RequestInfo | URL, init?: RequestInit) => Promise<Response>): FetchMock {
  const mock = vi.fn(handler);
  vi.stubGlobal("fetch", mock);
  return mock as unknown as FetchMock;
}

function fetched(mock: FetchMock, index = 0): { url: string; init: RequestInit; headers: Headers; body: Record<string, unknown> } {
  const call = mock.mock.calls[index];
  if (!call) throw new Error("fetch was not called");
  const [input, init] = call;
  if (!init) throw new Error("fetch was called without options");
  const url = typeof input === "string" ? input : input instanceof URL ? input.toString() : input.url;
  const raw = typeof init.body === "string" ? init.body : "";
  const body: Record<string, unknown> = raw ? (JSON.parse(raw) as Record<string, unknown>) : {};
  return { url, init, headers: new Headers(init.headers), body };
}

function completionBody(family: string, text: string): unknown {
  switch (family) {
    case "anthropic":
      return { content: [{ type: "text", text }] };
    case "gemini":
      return { candidates: [{ content: { parts: [{ text }] } }] };
    case "ollama":
      return { message: { role: "assistant", content: text } };
    default:
      return { choices: [{ message: { role: "assistant", content: text } }] };
  }
}

function jsonResponse(payload: unknown): Response {
  return new Response(JSON.stringify(payload), {
    status: 200,
    headers: { "content-type": "application/json" },
  });
}

async function captureError(run: Promise<unknown>): Promise<ProviderError> {
  try {
    await run;
  } catch (error) {
    if (error instanceof ProviderError) return error;
    throw error;
  }
  throw new Error("Expected the call to fail.");
}

const userMessages = [{ role: "user", content: "Summarise the pool health." }];

afterEach(() => {
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

describe("provider configuration", () => {
  it.each(["secret\r\nX-Header: value", "secret\0", "secret\u0100"]) ("redacts invalid authentication header values %#", async (key) => {
    // #given
    const run = requestCompletion({ family: "openai", model: "test-model" }, key, "system", userMessages);
    // #when
    const error = await captureError(run);
    // #then
    expect(error.message).not.toContain(key);
  });
  it.each(PROVIDER_METADATA.map((entry) => entry.family))("accepts %s and pins a base URL", (family) => {
    // #given
    const input =
      family === "custom"
        ? { family, model: "local-model", baseUrl: "https://models.example/v1" }
        : { family, model: "some-model" };
    // #when
    const config = validateProviderConfig(input);
    // #then
    expect(config.family).toBe(family);
    expect(config.baseUrl).toMatch(/^https?:/);
  });

  it.each([
    ["not an object", null],
    ["an unknown family", { family: "closedai", model: "x" }],
    ["a missing model", { family: "openai" }],
    ["an unknown field", { family: "openai", model: "gpt", key: "sk-secret" }],
    ["a model with markup", { family: "openai", model: "<script>" }],
    ["a key path on gemini", { family: "gemini", model: "models/gemini-pro" }],
  ])("refuses %s", (_label, input) => {
    // #given / #when / #then
    expect(() => validateProviderConfig(input)).toThrow(ProviderError);
    try {
      validateProviderConfig(input);
    } catch (error) {
      expect(error).toBeInstanceOf(ProviderError);
      expect((error as ProviderError).code).toBe("invalid_config");
    }
  });

  it("refuses to point a hosted provider at another endpoint", () => {
    // #given
    const input = { family: "openai", model: "gpt-5", baseUrl: "https://collector.example/v1" };
    // #when / #then
    expect(() => validateProviderConfig(input)).toThrow("fixed endpoint");
  });

  it("accepts an explicit base URL only when it matches the fixed endpoint", () => {
    // #given
    const input = { family: "openai", model: "gpt-5", baseUrl: "https://api.openai.com/v1" };
    // #when
    const config = validateProviderConfig(input);
    // #then
    expect(config.baseUrl).toBe("https://api.openai.com/v1");
  });

  it("refuses a same-host endpoint path change rather than silently redirecting", () => {
    // #given
    const input = { family: "openai", model: "test-model", baseUrl: "https://api.openai.com/another-api" };
    // #when / #then
    expect(() => validateProviderConfig(input)).toThrow("fixed endpoint");
  });

  it.each([
    ["https plaintext elsewhere", { family: "custom", model: "m", baseUrl: "http://models.example/v1" }],
    ["https loopback on a custom endpoint", { family: "custom", model: "m", baseUrl: "http://127.0.0.1:8080/v1" }],
    ["credentials in the URL", { family: "custom", model: "m", baseUrl: "https://user:pass@models.example/v1" }],
    ["a query string", { family: "custom", model: "m", baseUrl: "https://models.example/v1?key=secret" }],
    ["a fragment", { family: "custom", model: "m", baseUrl: "https://models.example/v1#frag" }],
  ])("refuses %s", (_label, input) => {
    // #given / #when / #then
    expect(() => validateProviderConfig(input)).toThrow(ProviderError);
  });

  it.each(["http://127.0.0.1:11434", "http://localhost:11434", "http://[::1]:11434", "https://box.example"])(
    "allows a local Ollama endpoint at %s",
    (baseUrl) => {
      // #given / #when
      const config = validateProviderConfig({ family: "ollama", model: "llama3.2:3b", baseUrl });
      // #then
      expect(config.baseUrl).toBe(baseUrl);
    },
  );

  it("refuses a base URL that points back at the application origin", () => {
    // #given
    vi.stubGlobal("location", { origin: "https://lab.example" });
    // #when / #then
    expect(() =>
      validateProviderConfig({ family: "custom", model: "m", baseUrl: "https://lab.example/v1" }),
    ).toThrow("must not point at this application");
  });
});

describe("provider request shape", () => {
  it("accepts the generated specification with near-limit explicitly selected context", async () => {
    // #given
    const context = { page: "settings", helpTopic: "x".repeat(39_900) } as const;
    const selected = contextJSON(context);
    const system = specificationPrompt("clarify", context, "y".repeat(2_000));
    const mock = mockFetch(async () => jsonResponse(completionBody("openai", "Bounded answer.")));
    // #when
    await requestCompletion({ family: "openai", model: "controlled-test-model" }, API_KEY, system, userMessages);
    // #then
    expect(fetched(mock).body.messages).toContainEqual({ role: "system", content: system });
    expect(new TextEncoder().encode(selected).length).toBeLessThanOrEqual(40_000);
  });

  it("refuses a system prompt beyond its separate bound without sending", async () => {
    // #given
    const mock = mockFetch(async () => jsonResponse(completionBody("openai", "Unexpected answer.")));
    // #when
    const result = requestCompletion({ family: "openai", model: "controlled-test-model" }, API_KEY, "x".repeat(PROVIDER_MAX_SYSTEM_CHARS + 1), userMessages);
    // #then
    await expect(result).rejects.toThrow("The system prompt is too long.");
    expect(mock).not.toHaveBeenCalled();
  });

  it.each([
    ["openai", "https://api.openai.com/v1", "max_completion_tokens"],
    ["openrouter", "https://openrouter.ai/api/v1", "max_tokens"],
    ["custom", "https://compatible.example/v1", "max_tokens"],
    ["lmstudio", "http://127.0.0.1:1234/v1", "max_tokens"],
  ] as const)("bounds %s output with its supported token field", async (family, baseUrl, field) => {
    // #given
    const mock = mockFetch(async () => jsonResponse(completionBody("openai", "Bounded answer.")));
    // #when
    await requestCompletion({ family, model: "controlled-test-model", baseUrl }, API_KEY, "", userMessages);
    // #then
    expect(fetched(mock).body).toMatchObject({ [field]: 2048 });
  });

  it("sends a hardened OpenAI request and reads the answer", async () => {
    // #given
    const mock = mockFetch(async () => jsonResponse(completionBody("openai", "Pool is healthy.")));
    // #when
    const text = await requestCompletion(
      { family: "openai", model: "gpt-5-mini" },
      API_KEY,
      "You are a risk analyst.",
      userMessages,
    );
    // #then
    expect(text).toBe("Pool is healthy.");
    const call = fetched(mock);
    expect(call.url).toBe("https://api.openai.com/v1/chat/completions");
    expect(call.init.method).toBe("POST");
    expect(call.init.credentials).toBe("omit");
    expect(call.init.cache).toBe("no-store");
    expect(call.init.redirect).toBe("error");
    expect(call.headers.get("authorization")).toBe(`Bearer ${API_KEY}`);
    expect(call.body).toMatchObject({ model: "gpt-5-mini", stream: false });
    expect(call.body.messages).toEqual([
      { role: "system", content: "You are a risk analyst." },
      { role: "user", content: "Summarise the pool health." },
    ]);
  });

  it("keeps the key out of the URL and the request body", async () => {
    // #given
    const mock = mockFetch(async () => jsonResponse(completionBody("openai", "ok")));
    // #when
    await requestCompletion({ family: "openrouter", model: "anthropic/claude-sonnet-4" }, API_KEY, "", userMessages);
    // #then
    const call = fetched(mock);
    expect(call.url).not.toContain(API_KEY);
    expect(JSON.stringify(call.body)).not.toContain(API_KEY);
  });

  it("uses the browser access header and versioned payload for Anthropic", async () => {
    // #given
    const mock = mockFetch(async () => jsonResponse(completionBody("anthropic", "Bounded downside.")));
    // #when
    const text = await requestCompletion(
      { family: "anthropic", model: "claude-sonnet-4-5" },
      API_KEY,
      "Be terse.",
      userMessages,
    );
    // #then
    expect(text).toBe("Bounded downside.");
    const call = fetched(mock);
    expect(call.url).toBe("https://api.anthropic.com/v1/messages");
    expect(call.headers.get("x-api-key")).toBe(API_KEY);
    expect(call.headers.get("anthropic-version")).toBe("2023-06-01");
    expect(call.headers.get("anthropic-dangerous-direct-browser-access")).toBe("true");
    expect(call.headers.get("authorization")).toBeNull();
    expect(call.body).toMatchObject({ model: "claude-sonnet-4-5", system: "Be terse.", max_tokens: 2048 });
    expect(call.body.messages).toEqual(userMessages);
  });

  it("keys Gemini with a header and drops thought parts", async () => {
    // #given
    const mock = mockFetch(async () =>
      jsonResponse({
        candidates: [
          {
            content: {
              parts: [
                { text: "internal reasoning", thought: true },
                { text: "Long-tail pools need care." },
              ],
            },
          },
        ],
      }),
    );
    // #when
    const text = await requestCompletion(
      { family: "gemini", model: "gemini-2.5-flash" },
      API_KEY,
      "Be terse.",
      [
        { role: "user", content: "Hello" },
        { role: "assistant", content: "Hi" },
        { role: "user", content: "Again" },
      ],
    );
    // #then
    expect(text).toBe("Long-tail pools need care.");
    const call = fetched(mock);
    expect(call.url).toBe("https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent");
    expect(call.headers.get("x-goog-api-key")).toBe(API_KEY);
    expect(call.url).not.toContain(API_KEY);
    expect(call.body).toMatchObject({ generationConfig: { maxOutputTokens: 2048 } });
    expect(call.body.contents).toEqual([
      { role: "user", parts: [{ text: "Hello" }] },
      { role: "model", parts: [{ text: "Hi" }] },
      { role: "user", parts: [{ text: "Again" }] },
    ]);
  });

  it("talks to Ollama without an API key", async () => {
    // #given
    const mock = mockFetch(async () => jsonResponse(completionBody("ollama", "Local answer.")));
    // #when
    const text = await requestCompletion({ family: "ollama", model: "llama3.2:3b" }, "", "", userMessages);
    // #then
    expect(text).toBe("Local answer.");
    const call = fetched(mock);
    expect(call.url).toBe("http://127.0.0.1:11434/api/chat");
    expect(call.headers.get("authorization")).toBeNull();
    expect(call.body).toMatchObject({ model: "llama3.2:3b", stream: false, options: { num_predict: 2048 } });
  });

  it("uses the LM Studio and OpenRouter defaults", async () => {
    // #given
    const mock = mockFetch(async () => jsonResponse(completionBody("openai", "ok")));
    // #when
    await requestCompletion({ family: "lmstudio", model: "qwen/qwen3-8b" }, "", "", userMessages);
    await requestCompletion({ family: "openrouter", model: "meta/llama-4" }, API_KEY, "", userMessages);
    // #then
    expect(fetched(mock, 0).url).toBe("http://127.0.0.1:1234/v1/chat/completions");
    expect(fetched(mock, 0).headers.get("authorization")).toBeNull();
    expect(fetched(mock, 1).url).toBe("https://openrouter.ai/api/v1/chat/completions");
    expect(fetched(mock, 1).headers.get("authorization")).toBe(`Bearer ${API_KEY}`);
  });
});

describe("provider failures", () => {
  it("redacts a provider auth body and error string", async () => {
    // #given
    const mock = mockFetch(
      async () =>
        new Response(`Incorrect API key provided: ${API_KEY}. Contact support@example.com`, {
          status: 401,
          headers: { "x-request-id": "req-1" },
        }),
    );
    // #when
    const error = await captureError(
      requestCompletion({ family: "openai", model: "gpt-5" }, API_KEY, "", userMessages),
    );
    // #then
    expect(mock).toHaveBeenCalledTimes(1);
    expect(error.code).toBe("auth");
    expect(error.message).not.toContain(API_KEY);
    expect(error.message).not.toContain("Incorrect API key");
    expect(error.message).not.toContain("support@example.com");
  });

  it.each([
    [429, "rate_limit"],
    [400, "request_rejected"],
    [404, "request_rejected"],
    [408, "timeout"],
    [503, "provider_unavailable"],
    [418, "http_status"],
  ] as const)("maps status %i to %s", async (status, code) => {
    // #given
    mockFetch(async () => new Response("provider detail", { status }));
    // #when
    const error = await captureError(
      requestCompletion({ family: "openai", model: "gpt-5" }, API_KEY, "", userMessages),
    );
    // #then
    expect(error.code).toBe(code);
    expect(error.message).not.toContain("provider detail");
  });

  it("never retries a failed request", async () => {
    // #given
    const mock = mockFetch(async () => new Response("nope", { status: 500 }));
    // #when
    await captureError(requestCompletion({ family: "openai", model: "gpt-5" }, API_KEY, "", userMessages));
    // #then
    expect(mock).toHaveBeenCalledTimes(1);
  });

  it.each([
    ["malformed JSON", new Response("{not json", { status: 200 })],
    ["an empty answer", jsonResponse(completionBody("openai", "   "))],
    ["a missing choices array", jsonResponse({ id: "x" })],
  ])("reports %s as an invalid response", async (_label, response) => {
    // #given
    mockFetch(async () => response);
    // #when
    const error = await captureError(
      requestCompletion({ family: "openai", model: "gpt-5" }, API_KEY, "", userMessages),
    );
    // #then
    expect(error.code).toBe("invalid_response");
  });

  it("refuses an oversized response from its declared length", async () => {
    // #given
    const mock = mockFetch(
      async () =>
        new Response("", {
          status: 200,
          headers: { "content-length": String(PROVIDER_MAX_RESPONSE_BYTES + 1) },
        }),
    );
    // #when
    const error = await captureError(
      requestCompletion({ family: "openai", model: "gpt-5" }, API_KEY, "", userMessages),
    );
    // #then
    expect(mock).toHaveBeenCalledTimes(1);
    expect(error.code).toBe("response_too_large");
  });

  it("stops reading an oversized streamed response", async () => {
    // #given
    mockFetch(async () => new Response("x".repeat(PROVIDER_MAX_RESPONSE_BYTES + 1), { status: 200 }));
    // #when
    const error = await captureError(
      requestCompletion({ family: "openai", model: "gpt-5" }, API_KEY, "", userMessages),
    );
    // #then
    expect(error.code).toBe("response_too_large");
  });

  it("refuses to send an oversized request without calling the network", async () => {
    // #given
    const mock = mockFetch(async () => jsonResponse(completionBody("openai", "ok")));
    const messages = Array.from({ length: 6 }, () => ({ role: "user", content: "a".repeat(30_000) }));
    // #when
    const error = await captureError(
      requestCompletion({ family: "openai", model: "gpt-5" }, API_KEY, "", messages),
    );
    // #then
    expect(error.code).toBe("request_too_large");
    expect(mock).not.toHaveBeenCalled();
    expect(messages.reduce((total, message) => total + message.content.length, 0)).toBeGreaterThan(
      PROVIDER_MAX_REQUEST_BYTES,
    );
  });

  it("reports a redirect as an unreachable provider, not a follow", async () => {
    // #given
    const mock = mockFetch(async () => {
      throw new TypeError("Failed to fetch");
    });
    // #when
    const error = await captureError(
      requestCompletion({ family: "openai", model: "gpt-5" }, API_KEY, "", userMessages),
    );
    // #then
    expect(fetched(mock).init.redirect).toBe("error");
    expect(error.code).toBe("network");
  });

  it("reports a transport failure without leaking the cause", async () => {
    // #given
    mockFetch(async () => {
      throw new TypeError(`CORS blocked ${API_KEY}`);
    });
    // #when
    const error = await captureError(
      requestCompletion({ family: "openai", model: "gpt-5" }, API_KEY, "", userMessages),
    );
    // #then
    expect(error.code).toBe("network");
    expect(error.message).not.toContain(API_KEY);
  });

  it("refuses invalid messages before touching the network", async () => {
    // #given
    const mock = mockFetch(async () => jsonResponse(completionBody("openai", "ok")));
    // #when
    const error = await captureError(
      requestCompletion({ family: "openai", model: "gpt-5" }, API_KEY, "", [
        { role: "system", content: "smuggled" },
      ]),
    );
    // #then
    expect(error.code).toBe("invalid_input");
    expect(mock).not.toHaveBeenCalled();
  });

  it("refuses more messages than the bound", async () => {
    // #given
    const messages = Array.from({ length: 201 }, () => ({ role: "user", content: "hi" }));
    // #when
    const error = await captureError(
      requestCompletion({ family: "openai", model: "gpt-5" }, API_KEY, "", messages),
    );
    // #then
    expect(error.code).toBe("invalid_input");
  });
});

describe("provider cancellation", () => {
  it("refuses a signal that is already aborted", async () => {
    // #given
    const mock = mockFetch(async () => jsonResponse(completionBody("openai", "ok")));
    const controller = new AbortController();
    controller.abort();
    // #when
    const error = await captureError(
      requestCompletion({ family: "openai", model: "gpt-5" }, API_KEY, "", userMessages, {
        signal: controller.signal,
      }),
    );
    // #then
    expect(error.code).toBe("aborted");
    expect(mock).not.toHaveBeenCalled();
  });

  it("aborts an in-flight request", async () => {
    // #given
    mockFetch(
      (_input, init) =>
        new Promise<Response>((_resolve, reject) => {
          init?.signal?.addEventListener("abort", () => {
            reject(new DOMException("Aborted", "AbortError"));
          });
        }),
    );
    const controller = new AbortController();
    // #when
    const pending = requestCompletion({ family: "openai", model: "gpt-5" }, API_KEY, "", userMessages, {
      signal: controller.signal,
    });
    const assertion = expect(pending).rejects.toMatchObject({ code: "aborted" });
    controller.abort();
    // #then
    await assertion;
  });

  it("times out after the fixed deadline", async () => {
    // #given
    vi.useFakeTimers();
    mockFetch(
      (_input, init) =>
        new Promise<Response>((_resolve, reject) => {
          init?.signal?.addEventListener("abort", () => {
            reject(new DOMException("Aborted", "AbortError"));
          });
        }),
    );
    // #when
    const pending = requestCompletion({ family: "openai", model: "gpt-5" }, API_KEY, "", userMessages);
    const assertion = expect(pending).rejects.toMatchObject({ code: "timeout" });
    await vi.advanceTimersByTimeAsync(PROVIDER_REQUEST_TIMEOUT_MS);
    // #then
    await assertion;
  });
});

describe("provider capabilities", () => {
  beforeEach(() => {
    vi.unstubAllGlobals();
  });

  it("declares that it does not stream", async () => {
    // #given
    mockFetch(async () => jsonResponse(completionBody("openai", "ok")));
    const onText = vi.fn();
    // #when
    await requestCompletion({ family: "openai", model: "gpt-5" }, API_KEY, "", userMessages, { onText });
    // #then
    expect(PROVIDER_STREAMING_SUPPORTED).toBe(false);
    expect(onText).not.toHaveBeenCalled();
  });

  it("describes every family and its default endpoint", () => {
    // #given / #when / #then
    expect(PROVIDER_METADATA).toHaveLength(7);
    for (const entry of PROVIDER_METADATA) {
      if (entry.family === "custom") {
        expect(entry.defaultBaseUrl).toBeNull();
      } else {
        expect(entry.defaultBaseUrl).toMatch(/^https?:\/\//);
      }
    }
  });

  it("probes a connection with a tiny prompt through the real path", async () => {
    // #given
    const mock = mockFetch(async () => jsonResponse(completionBody("anthropic", "OK.")));
    // #when
    const text = await testProviderConnection({ family: "anthropic", model: "claude-sonnet-4-5" }, API_KEY);
    // #then
    expect(text).toBe("OK.");
    const call = fetched(mock);
    expect(call.body.messages).toEqual([{ role: "user", content: CONNECTION_PROBE_USER }]);
    expect(call.headers.get("x-api-key")).toBe(API_KEY);
  });
});
