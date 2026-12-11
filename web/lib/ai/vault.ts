/**
 * Encrypted storage for the browser-side AI settings.
 *
 * The API key and the provider config live in one record in IndexedDB and are
 * sealed with AES-GCM under a non-extractable CryptoKey. Script can use the key
 * but cannot export its raw bytes. This keeps the key out of localStorage, out of the
 * source bundle and off any server.
 *
 * It is not XSS protection. A script that runs on this origin can call this
 * class, ask it to decrypt and read the plaintext. Sealing at rest only reduces
 * accidental plaintext exposure. A copied profile may contain both ciphertext
 * and the usable key; no protection from profile theft is promised.
 */

import {
  PROVIDER_METADATA,
  ProviderError,
  validateProviderConfig,
  type ProviderConfig,
} from "./provider";

const DB_NAME = "strategy-lab-ai-vault";
const DB_VERSION = 1;
const STORE_NAME = "secrets";
const KEY_ID = "provider-key";
const RECORD_ID = "provider-record";
const RECORD_VERSION = 1;
const IV_BYTES = 12;
const GCM_TAG_BYTES = 16;
const MAX_KEY_CHARS = 4_096;

export type VaultErrorCode = "unavailable" | "storage" | "corrupt" | "crypto" | "invalid_value";

/**
 * Safe to render: the message names the failure, never the stored value.
 */
export class VaultError extends Error {
  readonly code: VaultErrorCode;

  constructor(code: VaultErrorCode, message: string) {
    super(message);
    this.name = "VaultError";
    this.code = code;
  }
}

export interface VaultSecret {
  config: ProviderConfig;
  key: string;
}

export interface EncryptedValue {
  version: number;
  iv: ArrayBuffer;
  ciphertext: ArrayBuffer;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isCryptoKey(value: unknown): value is CryptoKey {
  if (!isRecord(value)) return false;
  return value.type === "secret" && isRecord(value.algorithm);
}

function requireSubtle(): SubtleCrypto {
  if (typeof crypto === "undefined" || !crypto.subtle) {
    throw new VaultError("unavailable", "This browser does not offer Web Crypto.");
  }
  return crypto.subtle;
}

/**
 * Sealing is exported so the crypto contract can be tested in a Node run, where
 * IndexedDB does not exist. Only the storage layer is browser-bound.
 */
export async function encryptVaultValue(key: CryptoKey, plaintext: string): Promise<EncryptedValue> {
  const subtle = requireSubtle();
  const iv = new Uint8Array(new ArrayBuffer(IV_BYTES));
  crypto.getRandomValues(iv);

  let ciphertext: ArrayBuffer;
  try {
    ciphertext = await subtle.encrypt(
      { name: "AES-GCM", iv },
      key,
      new TextEncoder().encode(plaintext),
    );
  } catch {
    throw new VaultError("crypto", "The secret could not be encrypted.");
  }

  return { version: RECORD_VERSION, iv: iv.buffer as ArrayBuffer, ciphertext };
}

export async function decryptVaultValue(key: CryptoKey, value: unknown): Promise<string> {
  const subtle = requireSubtle();

  if (!isRecord(value)) {
    throw new VaultError("corrupt", "The stored secret is not readable.");
  }
  if (value.version !== RECORD_VERSION) {
    throw new VaultError("corrupt", "The stored secret was written by an unsupported version.");
  }
  const iv = value.iv;
  if (!(iv instanceof ArrayBuffer) || iv.byteLength !== IV_BYTES) {
    throw new VaultError("corrupt", "The stored secret has an invalid nonce.");
  }
  const ciphertext = value.ciphertext;
  if (!(ciphertext instanceof ArrayBuffer) || ciphertext.byteLength < GCM_TAG_BYTES) {
    throw new VaultError("corrupt", "The stored secret has an invalid payload.");
  }

  let plaintext: ArrayBuffer;
  try {
    plaintext = await subtle.decrypt({ name: "AES-GCM", iv: new Uint8Array(iv) }, key, ciphertext);
  } catch {
    throw new VaultError("crypto", "The stored secret could not be decrypted.");
  }

  try {
    return new TextDecoder("utf-8", { fatal: true }).decode(plaintext);
  } catch {
    throw new VaultError("corrupt", "The stored secret is not readable.");
  }
}

/**
 * Validates the plaintext shape exactly, so a tampered record that decrypts but
 * carries extra fields is refused rather than silently stored again.
 */
export function parseVaultSecret(value: unknown): VaultSecret {
  if (!isRecord(value)) {
    throw new VaultError("invalid_value", "The secret must be an object.");
  }
  const fields = Object.keys(value);
  if (fields.length !== 2 || !fields.includes("config") || !fields.includes("key")) {
    throw new VaultError("invalid_value", "The secret must contain exactly a config and a key.");
  }

  let config: ProviderConfig;
  try {
    config = validateProviderConfig(value.config);
  } catch (error) {
    if (error instanceof ProviderError) {
      throw new VaultError("invalid_value", error.message);
    }
    throw new VaultError("invalid_value", "The stored provider settings are not valid.");
  }

  const rawKey = value.key;
  if (typeof rawKey !== "string") {
    throw new VaultError("invalid_value", "The stored API key must be text.");
  }
  const key = rawKey.trim();
  const local = PROVIDER_METADATA.some((entry) => entry.family === config.family && entry.local);
  if (!key && !local) {
    throw new VaultError("invalid_value", "The stored API key is empty.");
  }
  if (key.length > MAX_KEY_CHARS) {
    throw new VaultError("invalid_value", "The stored API key is too long.");
  }

  return { config, key };
}

function indexedDbFactory(): IDBFactory {
  if (typeof indexedDB === "undefined") {
    throw new VaultError("unavailable", "This browser does not offer IndexedDB.");
  }
  return indexedDB;
}

function storageError(): VaultError {
  return new VaultError("storage", "The encrypted store could not be read or written.");
}

function openDatabase(): Promise<IDBDatabase> {
  const factory = indexedDbFactory();

  return new Promise<IDBDatabase>((resolve, reject) => {
    let request: IDBOpenDBRequest;
    try {
      request = factory.open(DB_NAME, DB_VERSION);
    } catch {
      reject(storageError());
      return;
    }

    request.onupgradeneeded = () => {
      const db = request.result;
      if (!db.objectStoreNames.contains(STORE_NAME)) {
        db.createObjectStore(STORE_NAME);
      }
    };
    request.onerror = () => reject(storageError());
    request.onblocked = () => reject(storageError());
    request.onsuccess = () => resolve(request.result);
  });
}

function readValue(db: IDBDatabase, key: string): Promise<unknown> {
  return new Promise<unknown>((resolve, reject) => {
    let transaction: IDBTransaction;
    try {
      transaction = db.transaction(STORE_NAME, "readonly");
    } catch {
      reject(storageError());
      return;
    }
    const request = transaction.objectStore(STORE_NAME).get(key);
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(storageError());
  });
}

/**
 * All writes for one save happen in a single transaction, so a key can never be
 * persisted without the record it belongs to, or the other way round.
 */
function writeValues(db: IDBDatabase, entries: Array<readonly [string, unknown]>): Promise<void> {
  return new Promise<void>((resolve, reject) => {
    let transaction: IDBTransaction;
    try {
      transaction = db.transaction(STORE_NAME, "readwrite");
    } catch {
      reject(storageError());
      return;
    }

    transaction.oncomplete = () => resolve();
    transaction.onerror = () => reject(storageError());
    transaction.onabort = () => reject(storageError());

    try {
      const store = transaction.objectStore(STORE_NAME);
      for (const [key, value] of entries) {
        store.put(value, key);
      }
    } catch {
      transaction.abort();
      reject(storageError());
    }
  });
}

function deleteValues(db: IDBDatabase, keys: string[]): Promise<void> {
  return new Promise<void>((resolve, reject) => {
    let transaction: IDBTransaction;
    try {
      transaction = db.transaction(STORE_NAME, "readwrite");
    } catch {
      reject(storageError());
      return;
    }

    transaction.oncomplete = () => resolve();
    transaction.onerror = () => reject(storageError());
    transaction.onabort = () => reject(storageError());

    try {
      const store = transaction.objectStore(STORE_NAME);
      for (const key of keys) store.delete(key);
    } catch {
      transaction.abort();
      reject(storageError());
    }
  });
}

export class BrowserVault {
  /**
   * Stores the config and key together, reusing the existing CryptoKey when one
   * is already known so an overwrite cannot orphan the record from its key.
   */
  async save(value: unknown): Promise<void> {
    const secret = parseVaultSecret(value);
    const db = await openDatabase();
    try {
      const key = await this.ensureKey(db);
      const encrypted = await encryptVaultValue(key, JSON.stringify(secret));
      await writeValues(db, [
        [KEY_ID, key],
        [RECORD_ID, encrypted],
      ]);
    } finally {
      db.close();
    }
  }

  /**
   * Reads ciphertext and its key from one snapshot, including after another
   * tab replaces or deletes credentials. No cached key can become stale.
   */
  async load(): Promise<VaultSecret | null> {
    const db = await openDatabase();
    try {
      const snapshot = await new Promise<{ record: unknown; key: unknown }>((resolve, reject) => {
        const transaction = db.transaction(STORE_NAME, "readonly");
        const store = transaction.objectStore(STORE_NAME);
        const record = store.get(RECORD_ID);
        const key = store.get(KEY_ID);
        transaction.oncomplete = () => resolve({ record: record.result, key: key.result });
        transaction.onerror = () => reject(storageError());
        transaction.onabort = () => reject(storageError());
      });
      const stored = snapshot.record;
      if (stored === undefined) return null;
      if (!isCryptoKey(snapshot.key)) throw new VaultError("corrupt", "The stored encryption key is missing.");
      const key = snapshot.key;
      const plaintext = await decryptVaultValue(key, stored);

      let parsed: unknown;
      try {
        parsed = JSON.parse(plaintext);
      } catch {
        throw new VaultError("corrupt", "The stored secret is not readable.");
      }
      return parseVaultSecret(parsed);
    } finally {
      db.close();
    }
  }

  /** Removes both the record and its key. A later save starts a fresh key. */
  async delete(): Promise<void> {
    const db = await openDatabase();
    try {
      await deleteValues(db, [KEY_ID, RECORD_ID]);
    } finally {
      db.close();
    }
  }

  /**
   * This implementation retains no key between operations. This is not an
   * authentication lock: loading always reads the browser-local key again.
   */
  lock(): void {
    // No key is retained by this instance after an operation completes.
  }

  private async ensureKey(db: IDBDatabase): Promise<CryptoKey> {
    const stored = await readValue(db, KEY_ID);
    if (isCryptoKey(stored)) {
      return stored;
    }
    if (stored !== undefined) {
      throw new VaultError("corrupt", "The stored encryption key is not usable.");
    }

    const subtle = requireSubtle();
    let generated: CryptoKey;
    try {
      generated = await subtle.generateKey({ name: "AES-GCM", length: 256 }, false, [
        "encrypt",
        "decrypt",
      ]);
    } catch {
      throw new VaultError("crypto", "A new encryption key could not be created.");
    }

    return generated;
  }
}
