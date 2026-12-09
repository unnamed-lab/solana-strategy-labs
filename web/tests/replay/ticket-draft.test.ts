import { describe, expect, it } from "vitest";

import { DEFAULT_TICKET } from "@/lib/lab/ticket";
import { readTicketDraft } from "@/lib/lab/ticket-draft";

describe("Lab ticket survives replay navigation", () => {
  it("restores the complete edited ticket", () => {
    // #given
    const ticket = { ...DEFAULT_TICKET, name: "My retained setup", leverage: 5 };
    // #when
    const restored = readTicketDraft(JSON.stringify(ticket));
    // #then
    expect(restored).toEqual(ticket);
  });

  it.each(["", "not json", "null", '{"leverage":100}', JSON.stringify({ ...DEFAULT_TICKET, riskPct: -1 })])("refuses a malformed or unsafe draft %s", (raw) => {
    // #given / #when
    const restored = readTicketDraft(raw);
    // #then
    expect(restored).toEqual(DEFAULT_TICKET);
  });
});
