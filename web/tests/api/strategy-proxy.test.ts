import { describe, expect, it } from "vitest";

import { forwardedStrategyQuery } from "@/app/api/strategies/route";

describe("saved strategy proxy query", () => {
  it("forwards the documented paging parameters", () => {
    // #given
    const request = new Request("http://localhost:3000/api/strategies?limit=100&offset=200");

    // #when / #then
    expect(forwardedStrategyQuery(request)).toBe("?limit=100&offset=200");
  });

  it("drops parameters the list endpoint does not accept", () => {
    // #given
    const request = new Request("http://localhost:3000/api/strategies?owner=someone-else&limit=100");

    // #when / #then
    expect(forwardedStrategyQuery(request)).toBe("?limit=100");
  });

  it("sends no suffix when the request has no query", () => {
    // #given
    const request = new Request("http://localhost:3000/api/strategies");

    // #when / #then
    expect(forwardedStrategyQuery(request)).toBe("");
  });
});
