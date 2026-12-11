import { afterEach, describe, expect, it, vi } from "vitest";

import {
  BrowserVault,
  VaultError,
  decryptVaultValue,
  encryptVaultValue,
  parseVaultSecret,
  type EncryptedValue,
} from "@/lib/ai/vault";

const SECRET_KEY = "sk-live-9c1f-secret";

async function aesKey(): Promise<CryptoKey> {
  return crypto.subtle.generateKey({ name: "AES-GCM", length: 256 }, false, ["encrypt", "decrypt"]);
}

function bytesToLatin1(buffer: ArrayBuffer): string {
  const bytes = new Uint8Array(buffer);
  let text = "";
  for (const byte of bytes) text += String.fromCharCode(byte);
  return text;
}

function cloneRecord(record: EncryptedValue): EncryptedValue {
  return {
    version: record.version,
    iv: record.iv.slice(0),
    ciphertext: record.ciphertext.slice(0),
  };
}

async function captureVaultError(run: Promise<unknown>): Promise<VaultError> {
  try {
    await run;
  } catch (error) {
    if (error instanceof VaultError) return error;
    throw error;
  }
  throw new Error("Expected the call to fail.");
}

function captureSyncVaultError(run: () => unknown): VaultError {
  try {
    run();
  } catch (error) {
    if (error instanceof VaultError) return error;
    throw error;
  }
  throw new Error("Expected the call to fail.");
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("vault crypto", () => {
  it("round-trips a plaintext value", async () => {
    // #given
    const key = await aesKey();
    const plaintext = JSON.stringify({ config: { family: "openai", model: "gpt-5" }, key: SECRET_KEY });
    // #when
    const record = await encryptVaultValue(key, plaintext);
    const decrypted = await decryptVaultValue(key, record);
    // #then
    expect(decrypted).toBe(plaintext);
    expect(record.version).toBe(1);
    expect(record.iv.byteLength).toBe(12);
  });

  it("uses a fresh nonce for every encryption", async () => {
    // #given
    const key = await aesKey();
    // #when
    const first = await encryptVaultValue(key, SECRET_KEY);
    const second = await encryptVaultValue(key, SECRET_KEY);
    // #then
    expect(bytesToLatin1(first.iv)).not.toBe(bytesToLatin1(second.iv));
    expect(bytesToLatin1(first.ciphertext)).not.toBe(bytesToLatin1(second.ciphertext));
  });

  it("does not leave the secret readable in the ciphertext", async () => {
    // #given
    const key = await aesKey();
    // #when
    const record = await encryptVaultValue(key, JSON.stringify({ key: SECRET_KEY }));
    // #then
    expect(bytesToLatin1(record.ciphertext)).not.toContain(SECRET_KEY);
    expect(bytesToLatin1(record.ciphertext)).not.toContain("provider");
  });

  it("rejects a flipped ciphertext byte", async () => {
    // #given
    const key = await aesKey();
    const record = cloneRecord(await encryptVaultValue(key, SECRET_KEY));
    const bytes = new Uint8Array(record.ciphertext);
    bytes[0] = bytes[0]! ^ 0xff;
    // #when
    const error = await captureVaultError(decryptVaultValue(key, record));
    // #then
    expect(error.code).toBe("crypto");
  });

  it("rejects a flipped nonce byte", async () => {
    // #given
    const key = await aesKey();
    const record = cloneRecord(await encryptVaultValue(key, SECRET_KEY));
    const bytes = new Uint8Array(record.iv);
    bytes[0] = bytes[0]! ^ 0xff;
    // #when
    const error = await captureVaultError(decryptVaultValue(key, record));
    // #then
    expect(error.code).toBe("crypto");
  });

  it("rejects a truncated nonce before decryption", async () => {
    // #given
    const key = await aesKey();
    const record = cloneRecord(await encryptVaultValue(key, SECRET_KEY));
    record.iv = record.iv.slice(0, 8);
    // #when
    const error = await captureVaultError(decryptVaultValue(key, record));
    // #then
    expect(error.code).toBe("corrupt");
  });

  it("rejects an unknown record version", async () => {
    // #given
    const key = await aesKey();
    const record = cloneRecord(await encryptVaultValue(key, SECRET_KEY));
    record.version = 2;
    // #when
    const error = await captureVaultError(decryptVaultValue(key, record));
    // #then
    expect(error.code).toBe("corrupt");
  });

  it("rejects a ciphertext that is not an ArrayBuffer", async () => {
    // #given
    const key = await aesKey();
    const record = await encryptVaultValue(key, SECRET_KEY);
    const tampered = { version: 1, iv: record.iv, ciphertext: "not-a-buffer" };
    // #when
    const error = await captureVaultError(decryptVaultValue(key, tampered));
    // #then
    expect(error.code).toBe("corrupt");
  });

  it("rejects a non-object record", async () => {
    // #given
    const key = await aesKey();
    // #when
    const error = await captureVaultError(decryptVaultValue(key, "nope"));
    // #then
    expect(error.code).toBe("corrupt");
  });

  it("rejects decryption under a different key", async () => {
    // #given
    const key = await aesKey();
    const other = await aesKey();
    const record = await encryptVaultValue(key, SECRET_KEY);
    // #when
    const error = await captureVaultError(decryptVaultValue(other, record));
    // #then
    expect(error.code).toBe("crypto");
  });

  it("fails closed when Web Crypto is missing", async () => {
    // #given
    const key = await aesKey();
    vi.stubGlobal("crypto", undefined);
    // #when
    const error = await captureVaultError(encryptVaultValue(key, SECRET_KEY));
    // #then
    expect(error.code).toBe("unavailable");
  });
});

describe("vault plaintext shape", () => {
  const config = { family: "openai", model: "gpt-5" } as const;

  it("accepts exactly a config and a key", () => {
    // #given / #when
    const secret = parseVaultSecret({ config, key: SECRET_KEY });
    // #then
    expect(secret.key).toBe(SECRET_KEY);
    expect(secret.config.baseUrl).toBe("https://api.openai.com/v1");
  });

  it.each([
    ["an extra field", { config, key: SECRET_KEY, token: "smuggled" }],
    ["a missing key", { config }],
    ["a non-text key", { config, key: 42 }],
    ["an empty key for a hosted provider", { config, key: "   " }],
    ["an invalid config", { config: { family: "openai" }, key: SECRET_KEY }],
    ["a non-object", "provider-record"],
  ])("refuses %s", (_label, value) => {
    // #given / #when
    const error = captureSyncVaultError(() => parseVaultSecret(value));
    // #then
    expect(error.code).toBe("invalid_value");
    expect(error.message).not.toContain(SECRET_KEY);
  });

  it("allows an empty key for local providers only", () => {
    // #given
    const ollama = { family: "ollama", model: "llama3.2:3b" } as const;
    const lmstudio = { family: "lmstudio", model: "qwen/qwen3-8b" } as const;
    // #when
    const localSecret = parseVaultSecret({ config: ollama, key: "" });
    const desktopSecret = parseVaultSecret({ config: lmstudio, key: "  " });
    // #then
    expect(localSecret.key).toBe("");
    expect(desktopSecret.key).toBe("");
  });

  it("recognises a record that decrypts but carries an extra field", async () => {
    // #given
    const key = await aesKey();
    const payload = JSON.stringify({ config, key: SECRET_KEY, extra: true });
    const record = await encryptVaultValue(key, payload);
    // #when
    const plaintext = await decryptVaultValue(key, record);
    const error = captureSyncVaultError(() => parseVaultSecret(JSON.parse(plaintext)));
    // #then
    expect(error.code).toBe("invalid_value");
  });

  it("reports unreadable plaintext after decryption", async () => {
    // #given
    const key = await aesKey();
    const record = await encryptVaultValue(key, "{not json");
    // #when
    const plaintext = await decryptVaultValue(key, record);
    // #then
    expect(() => parseVaultSecret(JSON.parse(plaintext))).toThrow(SyntaxError);
  });
});

describe("vault storage without IndexedDB", () => {
  it("reports that storage is unavailable instead of pretending to save", async () => {
    // #given
    vi.stubGlobal("indexedDB", undefined);
    const vault = new BrowserVault();
    // #when
    const error = await captureVaultError(vault.save({ config: { family: "openai", model: "gpt-5" }, key: SECRET_KEY }));
    // #then
    expect(error.code).toBe("unavailable");
  });

  it("reports unavailable on load, delete and lock without crashing", async () => {
    // #given
    vi.stubGlobal("indexedDB", undefined);
    const vault = new BrowserVault();
    // #when
    const loadError = await captureVaultError(vault.load());
    const deleteError = await captureVaultError(vault.delete());
    // #then
    expect(loadError.code).toBe("unavailable");
    expect(deleteError.code).toBe("unavailable");
    expect(() => vault.lock()).not.toThrow();
    expect(vault.lock()).toBeUndefined();
  });

  it("validates a save before it reaches storage", async () => {
    // #given
    vi.stubGlobal("indexedDB", undefined);
    const vault = new BrowserVault();
    // #when
    const error = await captureVaultError(vault.save({ config: { family: "openai", model: "gpt-5" } }));
    // #then
    expect(error.code).toBe("invalid_value");
  });
});
