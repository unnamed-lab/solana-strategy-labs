"use client";

import { useEffect, useRef, useState, type ReactElement } from "react";

import { Button } from "@/components/ui/primitives";
import { contextJSON, PROMPT_TASKS, specificationPrompt, type PromptTask } from "@/lib/ai/prompts";
import { PROVIDER_METADATA, ProviderError, providerCompatibilityNotice, requestCompletion, testProviderConnection, validateProviderConfig, type ChatMessage, type ProviderConfig, type ProviderFamily } from "@/lib/ai/provider";
import { parseAssistantDraft } from "@/lib/ai/strategy";
import { BrowserVault } from "@/lib/ai/vault";
import type { Strategy } from "@/lib/contract/strategy";
import type { IndicatorSpec } from "@/lib/contract/indicators";

const CONTROL = "min-h-11 w-full min-w-0 rounded-input border border-line-strong bg-surface-2 px-3 py-2 text-sm text-ink focus-visible:outline-2 focus-visible:outline-accent disabled:opacity-50";

export function Copilot({ strategy, catalogue, disabled, onPropose }: { strategy: Strategy | null; catalogue: IndicatorSpec[]; disabled: boolean; onPropose: (draft: Strategy | null) => void }): ReactElement {
  const [config, setConfig] = useState<ProviderConfig>({ family: "openai", model: "", baseUrl: "https://api.openai.com/v1" });
  const [key, setKey] = useState("");
  const keyInput = useRef<HTMLInputElement | null>(null);
  const [custom, setCustom] = useState("");
  const [task, setTask] = useState<PromptTask>("generate");
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [prompt, setPrompt] = useState("");
  const [share, setShare] = useState(false);
  const [approved, setApproved] = useState(false);
  const [busy, setBusy] = useState(false);
  const [storageBusy, setStorageBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const controller = useRef<AbortController | null>(null);
  const vault = useRef<BrowserVault | null>(null);
  const revision = useRef(0);
  const storageLock = useRef(false);
  const metadata = PROVIDER_METADATA.find((item) => item.family === config.family)!;
  const incompatibility = providerCompatibilityNotice(config.baseUrl);
  const context = { page: "strategies" as const, strategy, validation: strategy ? [] : ["Editor has incomplete or invalid rules"] };
  const system = specificationPrompt(task, share ? context : undefined, custom);

  function replaceKey(value: string): void {
    setKey(value);
    if (keyInput.current) keyInput.current.value = value;
  }

  useEffect(() => () => { controller.current?.abort(); vault.current?.lock(); }, []);

  const strategyIdentity = JSON.stringify(strategy);
  useEffect(() => { controller.current?.abort(); }, [strategyIdentity]);

  function changeConfig(next: ProviderConfig): void {
    revision.current += 1; controller.current?.abort(); controller.current = null;
    setConfig(next); setApproved(false); setMessages([]); setBusy(false); setError(null);
    setNotice("Provider configuration changed. Conversation cleared. Confirm this destination before sending.");
  }

  async function storage(action: "save" | "load" | "delete"): Promise<void> {
    if (storageLock.current || busy || disabled) return;
    storageLock.current = true; setStorageBusy(true);
    setError(null); setNotice(null);
    vault.current ??= new BrowserVault();
    try {
      if (action === "save") { await vault.current.save({ config, key }); setNotice("Encrypted credentials saved in this browser only. Conversation was not saved."); }
      if (action === "load") {
        const saved = await vault.current.load();
        if (saved) { changeConfig(saved.config); replaceKey(saved.key); setNotice("Local credentials loaded. Confirm the provider destination before sending."); }
        else setNotice("No local credentials have been saved.");
      }
      if (action === "delete") { await vault.current.delete(); replaceKey(""); setApproved(false); setNotice("Local credentials deleted. Saved application strategies are unchanged."); }
    } catch { setError("Local credential storage is unavailable or unreadable. You can keep the key in memory, or delete the local record and configure it again."); }
    finally { storageLock.current = false; setStorageBusy(false); }
  }

  async function send(connectionTest = false): Promise<void> {
    if (controller.current || busy || storageLock.current || disabled || !approved || (!connectionTest && !prompt.trim())) return;
    const currentRevision = ++revision.current;
    const abort = new AbortController(); controller.current = abort;
    setBusy(true); setError(null); setNotice(null);
    try {
      const validated = validateProviderConfig(config);
      if (connectionTest) {
        await testProviderConnection(validated, key, { signal: abort.signal });
        if (abort.signal.aborted) throw new ProviderError("aborted", "The request was cancelled.");
        if (revision.current === currentRevision) setNotice("Provider answered a direct browser request. This checks connectivity, not strategy quality.");
      } else {
        const next: ChatMessage[] = [...messages, { role: "user", content: prompt }];
        const answer = await requestCompletion(validated, key, system, next, { signal: abort.signal });
        if (abort.signal.aborted) throw new ProviderError("aborted", "The request was cancelled.");
        if (revision.current !== currentRevision) return;
        setMessages([...next, { role: "assistant", content: answer }]); setPrompt("");
        setNotice("Response received. If it contains a strategy, review it explicitly. Nothing was saved or run.");
      }
    } catch (failure) {
      if (revision.current === currentRevision) setError(failure instanceof ProviderError ? failure.message : "Provider request failed. Check the configuration and retry.");
    } finally {
      if (revision.current === currentRevision) { setBusy(false); controller.current = null; }
    }
  }

  function review(text: string): void {
    onPropose(null);
    try { onPropose(parseAssistantDraft(text, catalogue)); setError(null); }
    catch (failure) { setError(failure instanceof Error ? failure.message : "No valid strategy JSON. Ask the provider for a correction."); }
  }

  async function copyPrompt(): Promise<void> {
    try { await navigator.clipboard.writeText(system); setNotice("Specification prompt copied. It contains only the context selected below, not credentials."); }
    catch { setError("Clipboard unavailable. Copy the prompt from Inspect outgoing context."); }
  }

  return <div className="min-w-0 space-y-4">
    <p className="max-w-prose text-sm leading-6 text-muted">Use your own provider to clarify a hypothesis or propose rule edits. Requests go directly from this browser to that provider, which receives your prompt. Conversations stay in memory and are not sent to Strategy Lab.</p>
    <fieldset disabled={busy || storageBusy || disabled} className="grid min-w-0 gap-3 sm:grid-cols-2"><legend className="sr-only">Browser-only AI provider</legend>
      <label className="space-y-2 text-sm text-muted"><span>Provider</span><select className={CONTROL} value={config.family} onChange={(event) => { const family = event.target.value as ProviderFamily; changeConfig({ family, model: "", ...(PROVIDER_METADATA.find((item) => item.family === family)?.defaultBaseUrl ? { baseUrl: PROVIDER_METADATA.find((item) => item.family === family)!.defaultBaseUrl! } : {}) }); replaceKey(""); }}>{PROVIDER_METADATA.map((provider) => <option key={provider.family} value={provider.family}>{provider.label}</option>)}</select></label>
      <label className="space-y-2 text-sm text-muted"><span>Model identifier (required)</span><input className={CONTROL} type="text" autoComplete="off" maxLength={200} value={config.model} onChange={(event) => changeConfig({ ...config, model: event.target.value })} /></label>
      <label className="space-y-2 text-sm text-muted"><span>Provider base URL</span><input className={CONTROL} type="url" autoComplete="off" spellCheck={false} maxLength={2048} readOnly={!metadata.local && config.family !== "custom"} value={config.baseUrl ?? ""} onChange={(event) => changeConfig({ ...config, baseUrl: event.target.value })} /></label>
      <label className="space-y-2 text-sm text-muted"><span>API key {metadata.local ? "(optional for local servers)" : "(required)"}</span><input ref={keyInput} className={CONTROL} type="password" autoComplete="new-password" spellCheck={false} maxLength={4096} onChange={(event) => { setKey(event.target.value); setApproved(false); }} /></label>
    </fieldset>
    <p className="text-sm leading-6 text-muted">Local Ollama and LM Studio require reachable loopback hosts and explicit CORS permission for this app origin. Do not disable browser security or expose an unrestricted server publicly. HTTPS is required remotely. Responses are currently non-streaming.</p>
    {incompatibility ? <p role="status" className="max-w-prose break-words text-sm leading-6 text-warn">{incompatibility}</p> : null}
    <div className="flex flex-wrap gap-2">
      <Button type="button" variant="secondary" disabled={busy || storageBusy || disabled} onClick={() => void storage("save")}>Remember encrypted credentials</Button>
      <Button type="button" variant="secondary" disabled={busy || storageBusy || disabled} onClick={() => void storage("load")}>Load local credentials</Button>
      <Button type="button" variant="quiet" disabled={busy || storageBusy || disabled} onClick={() => void storage("delete")}>Delete local credentials</Button>
      <Button type="button" variant="quiet" disabled={busy || storageBusy || disabled} onClick={() => { replaceKey(""); setApproved(false); vault.current?.lock(); setNotice("In-memory key cleared. Any remembered credentials remain in this browser until deleted."); }}>Clear in-memory key</Button>
    </div>
    <p className="text-sm leading-6 text-muted">Optional persistence uses IndexedDB and AES-GCM with a non-extractable browser key. It does not protect against active XSS, malicious extensions or compromised dependencies. Loss of the browser profile or key is not recoverable. Conversation persistence is not enabled.</p>
    <label className="flex min-h-11 items-start gap-3 py-2 text-sm text-ink"><input className="mt-1" type="checkbox" checked={approved} disabled={busy || disabled} onChange={(event) => setApproved(event.target.checked)} /><span>I approve direct requests to {config.baseUrl || "the configured provider"} using model {config.model || "not yet specified"}. No previous provider conversation will be transferred.</span></label>
    <Button type="button" variant="secondary" disabled={!approved || busy || disabled || !!incompatibility} onClick={() => void send(true)}>Test provider connection</Button>
    <fieldset disabled={busy || disabled} className="space-y-3"><legend className="sr-only">Conversation context and task</legend>
      <label className="block space-y-2 text-sm text-muted"><span>Research task</span><select className={CONTROL} value={task} onChange={(event) => setTask(event.target.value as PromptTask)}>{Object.keys(PROMPT_TASKS).map((id) => <option key={id} value={id}>{id}</option>)}</select></label>
      <label className="block space-y-2 text-sm text-muted"><span>Additional system instructions (optional, memory only)</span><textarea className={CONTROL} maxLength={2000} value={custom} autoComplete="off" onChange={(event) => setCustom(event.target.value)} /></label>
      <label className="flex min-h-11 items-center gap-3 text-sm text-ink"><input type="checkbox" checked={share} onChange={(event) => setShare(event.target.checked)} />Include the current strategy rules in the next request</label>
    </fieldset>
    <details><summary className="min-h-11 cursor-pointer text-sm text-ink">Inspect outgoing context and specification prompt</summary><p className="text-sm text-muted">The provider receives this system prompt plus the message history shown below and your next message. No credentials are included in this preview.</p><pre className="max-h-80 overflow-auto whitespace-pre-wrap break-all text-xs text-muted">{share ? contextJSON(context) : "No editor context selected."}{"\n\n"}{system}</pre></details>
    <Button type="button" variant="quiet" onClick={() => void copyPrompt()}>Copy specification prompt</Button>
    <section aria-label="Copilot conversation" className="min-w-0 space-y-4">
      {messages.length === 0 ? <p className="text-sm text-muted">No conversation yet. Describe the hypothesis, timeframe, entry, exit and risk you want to test. No market data or results are included automatically.</p> : null}
      {messages.map((message, index) => <div key={index} className="min-w-0 space-y-2 border-t border-line pt-3"><h3 className="text-sm font-medium text-ink">{message.role === "user" ? "You" : "Copilot · unverified response"}</h3><p className="whitespace-pre-wrap break-words text-sm leading-6 text-muted">{message.content}</p>{message.role === "assistant" ? <Button type="button" variant="secondary" disabled={busy || disabled || !strategy} onClick={() => review(message.content)}>Review as strategy draft</Button> : null}</div>)}
      {busy ? <p role="status" className="text-sm text-muted">Waiting for the provider. You can stop this request.</p> : null}
      <label className="block space-y-2 text-sm text-muted"><span>Message to Copilot</span><textarea className={`${CONTROL} min-h-28`} autoComplete="off" maxLength={12000} disabled={busy || disabled} value={prompt} onChange={(event) => setPrompt(event.target.value)} /></label>
      <div className="flex flex-wrap gap-2"><Button type="button" disabled={busy || disabled || !approved || !prompt.trim() || !!incompatibility} onClick={() => void send()}>{error ? "Retry message" : "Send to provider"}</Button><Button type="button" variant="secondary" disabled={!busy} onClick={() => controller.current?.abort()}>Stop generation</Button><Button type="button" variant="quiet" disabled={busy} onClick={() => { setMessages([]); setPrompt(""); setError(null); setNotice("Conversation cleared from this workspace."); }}>Clear conversation</Button></div>
    </section>
    {notice ? <p role="status" className="text-sm text-muted">{notice}</p> : null}
    {error ? <p role="alert" className="break-words text-sm text-neg">{error}</p> : null}
  </div>;
}
