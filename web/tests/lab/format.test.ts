import { describe, expect, it } from "vitest";

import {
  formatCompact,
  formatCompactUsd,
  formatPercent,
  formatPrice,
  formatRate,
  formatSignedUsd,
} from "@/lib/format";

describe("format", () => {
  describe("#given a token volume", () => {
    describe("#when it is written compactly", () => {
      it("#then the suffix is fixed, so server and client render the same string", () => {
        expect(formatCompact(12_400)).toBe("12.4K");
        expect(formatCompact(310_000)).toBe("310K");
        expect(formatCompact(1_200_000)).toBe("1.2M");
        expect(formatCompact(950)).toBe("950");
        expect(formatCompactUsd(2_400_000)).toBe("$2.4M");
      });
    });
  });

  describe("#given a return as a fraction", () => {
    describe("#when it is written as a percentage", () => {
      it("#then the sign is explicit and the minus is typographic", () => {
        expect(formatPercent(0.0158)).toBe("+1.58%");
        expect(formatPercent(-0.6384)).toBe("\u221263.84%");
        expect(formatPercent(0)).toBe("0.00%");
        expect(formatPercent(0.5, 1, false)).toBe("50.0%");
      });
    });
  });

  describe("#given a price", () => {
    describe("#when it is written", () => {
      it("#then the digits follow the magnitude", () => {
        expect(formatPrice(182.4)).toBe("182.40");
        expect(formatPrice(1.23456)).toBe("1.2346");
        expect(formatPrice(0.0000123)).toBe("0.000012");
      });
    });
  });

  describe("#given a modelled funding rate", () => {
    describe("#when it is written", () => {
      it("#then four decimal places of a percent are kept", () => {
        expect(formatRate(0.0003333)).toBe("0.0333%");
      });
    });
  });

  describe("#given a signed dollar amount", () => {
    describe("#when it is written", () => {
      it("#then the sign is outside the currency symbol", () => {
        expect(formatSignedUsd(17.54)).toBe("+$17.54");
        expect(formatSignedUsd(-3.5)).toBe("\u2212$3.50");
      });
    });
  });
});
