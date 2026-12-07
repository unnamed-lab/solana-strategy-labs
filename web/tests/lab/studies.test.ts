import { describe, expect, it } from "vitest";

import {
  MAX_STUDIES,
  createStudy,
  describeStudy,
  parseStudies,
  serialiseStudies,
  studyId,
} from "@/lib/lab/studies";

describe("studies", () => {
  it("round trips a study through storage", () => {
    // #given one EMA study
    const study = createStudy("ema", { period: 50 });

    // #when it is written and read back
    const restored = parseStudies(serialiseStudies([study]));

    // #then it is the same study
    expect(restored).toHaveLength(1);
    expect(restored[0]?.name).toBe("ema");
    expect(restored[0]?.params.period).toBe(50);
  });

  it("treats malformed storage as empty rather than throwing", () => {
    expect(parseStudies("")).toEqual([]);
    expect(parseStudies("{not json")).toEqual([]);
    expect(parseStudies('{"name":"ema"}')).toEqual([]);
  });

  it("drops an indicator this build cannot draw", () => {
    // #given storage naming an unknown indicator
    const raw = JSON.stringify([{ name: "not_an_indicator", params: { period: 20 } }]);

    // #when parsed
    // #then nothing is offered that the registry does not have
    expect(parseStudies(raw)).toEqual([]);
  });

  it("deduplicates the same parameters and caps the list", () => {
    // #given the same study written twice
    const once = createStudy("rsi", { period: 14 });
    const twice = parseStudies(JSON.stringify([once, once]));

    // #then it is stored once
    expect(twice).toHaveLength(1);
    expect(twice[0]?.id).toBe(studyId("rsi", { period: 14 }));

    // #and a list longer than the cap is truncated
    const many = Array.from({ length: MAX_STUDIES + 4 }, (_, index) => ({
      name: "ema",
      params: { period: 5 + index },
    }));
    expect(parseStudies(JSON.stringify(many)).length).toBe(MAX_STUDIES);
  });

  it("describes a study with its parameters", () => {
    expect(describeStudy(createStudy("macd", { fast: 12, slow: 26, signal: 9 }))).toBe("MACD 12 26 9");
  });
});
