import { describe, expect, it } from "vitest";
import { redact, redactObject, safeUrl } from "./support/redact";

describe("diagnostic credential redaction", () => {
  it("removes all query values, URL credentials and fragments", () => {
    // #given credentials in every URL location
    const input = "https://person:private@example.com/api?key=private&unrecognised=private#private";
    // #when sanitising a diagnostic URL
    const result = safeUrl(input);
    // #then no credential value survives
    expect(result).not.toContain("private");
  });
  it("redacts credential-labelled console messages and bearer tokens", () => {
    // #given a credential-bearing message
    const input = 'x-strategy-csrf: private authorization=private Bearer private nonce=private';
    // #when captured as a console event
    const result = redact(input);
    // #then values are not retained
    expect(result).not.toContain("private");
  });
  it("redacts nested secret fields without exposing cookie objects", () => {
    // #given nested metadata
    const input = { detail: { csrf_token: "private", cookie: { value: "private" } } };
    // #when exported as structured metadata
    const result = redactObject(input);
    // #then nested values are absent
    expect(JSON.stringify(result)).not.toContain("private");
  });
});
