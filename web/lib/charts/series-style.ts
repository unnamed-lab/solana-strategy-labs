export type SeriesTheme = "dark" | "light";

export interface IndicatorSeriesIdentity {
  name: string;
  parameters: Readonly<Record<string, unknown>>;
  component?: string | null;
}

export interface IndicatorSeriesStyle {
  color: string;
  width: 1 | 2 | 3;
  dashed: boolean;
}

// Chart data colours are independent of action, candle and risk-state tokens.
// Light variants retain their hue while meeting text contrast on white surfaces.
export const SERIES_COLOURS = {
  amber: { dark: "#f59e0b", light: "#92400e" },
  sky: { dark: "#38bdf8", light: "#0369a1" },
  violet: { dark: "#a78bfa", light: "#6d28d9" },
  lavender: { dark: "#c4b5fd", light: "#7e22ce" },
  plum: { dark: "#d8b4fe", light: "#a21caf" },
  pink: { dark: "#f472b6", light: "#be185d" },
  lime: { dark: "#a3e635", light: "#3f6212" },
  rose: { dark: "#fb7185", light: "#be123c" },
  cyan: { dark: "#67e8f9", light: "#0e7490" },
  orange: { dark: "#fdba74", light: "#9a3412" },
  teal: { dark: "#5eead4", light: "#0f766e" },
  blue: { dark: "#93c5fd", light: "#1d4ed8" },
} as const;

type ColourKey = keyof typeof SERIES_COLOURS;
const VARIANTS: readonly ColourKey[] = ["amber", "sky", "cyan", "pink", "orange", "teal", "blue", "violet"];
const FAMILIES: Readonly<Record<string, readonly ColourKey[]>> = {
  sma: ["cyan"], ema: ["amber"], rsi: ["pink"], atr: ["orange"],
  bbands: ["violet", "lavender", "plum"], donchian: ["teal", "cyan"],
  macd: ["sky", "orange", "violet"], stoch: ["lime", "rose"],
  adx: ["amber", "cyan", "rose"], volsma: ["blue"], vwap: ["teal"],
  returns: ["blue"], bollinger_pos: ["violet"], volume_spike: ["orange"],
  ema_slope: ["amber"], ema_cross: ["sky"],
};
const COMPONENTS: Readonly<Record<string, readonly string[]>> = {
  bbands: ["upper", "middle", "lower"], donchian: ["upper", "lower"],
  macd: ["line", "signal", "histogram"], stoch: ["k", "d"], adx: ["adx", "plus_di", "minus_di"],
};

export function stableSeriesHash(value: string): number {
  let hash = 2166136261;
  for (const character of value) hash = Math.imul(hash ^ character.charCodeAt(0), 16777619);
  return hash >>> 0;
}

/** Excludes chart position, source, pool, session and timeframe on purpose. */
export function indicatorColourIdentity(identity: IndicatorSeriesIdentity): string {
  return JSON.stringify([identity.name.toLowerCase(), Object.entries(identity.parameters)
    .filter(([, value]) => value !== null && value !== undefined)
    .sort(([left], [right]) => left.localeCompare(right)), identity.component ?? "value"]);
}

export function indicatorSeriesStyle(
  identity: IndicatorSeriesIdentity,
  theme: SeriesTheme = "dark",
  custom: Partial<IndicatorSeriesStyle> = {},
): IndicatorSeriesStyle {
  const name = identity.name.toLowerCase();
  const component = identity.component ?? "value";
  const output = Math.max(0, COMPONENTS[name]?.indexOf(component) ?? 0);
  const family = FAMILIES[name];
  const period = identity.parameters.period;
  let key: ColourKey = family?.[output] ?? VARIANTS[stableSeriesHash(indicatorColourIdentity(identity)) % VARIANTS.length] ?? "sky";
  if (name === "ema") {
    key = period === 20 ? "amber" : period === 50 ? "sky"
      : VARIANTS[stableSeriesHash(indicatorColourIdentity(identity)) % VARIANTS.length] ?? "cyan";
  } else if (family?.length === 1 && typeof period === "number" && period !== 14 && period !== 20 && period !== 1) {
    key = VARIANTS[stableSeriesHash(indicatorColourIdentity(identity)) % VARIANTS.length] ?? key;
  }
  return {
    color: custom.color ?? SERIES_COLOURS[key][theme],
    width: custom.width ?? (name === "bbands" || name === "donchian" ? 1 : 2),
    dashed: custom.dashed ?? (name === "ema" && period === 50 || component === "middle" || component === "signal" || component === "d" || component === "plus_di" || component === "minus_di"),
  };
}

/** Existing explicit ChartLine colours win over generated theme defaults. */
export function chartLineStyle(line: IndicatorSeriesStyle & {
  defaultColor?: string;
  identity?: IndicatorSeriesIdentity;
}, theme: SeriesTheme): IndicatorSeriesStyle {
  return line.identity === undefined || line.color !== line.defaultColor ? line
    : indicatorSeriesStyle(line.identity, theme, { width: line.width, dashed: line.dashed });
}

export function seriesThemeForSurface(colour: string): SeriesTheme {
  const channels = colour.startsWith("#") && /^#[\da-f]{6}$/i.test(colour)
    ? [1, 3, 5].map((offset) => parseInt(colour.slice(offset, offset + 2), 16))
    : colour.match(/[\d.]+/g)?.slice(0, 3).map(Number);
  if (channels === undefined || channels.length !== 3) return "dark";
  return ((channels[0] ?? 0) * 0.2126 + (channels[1] ?? 0) * 0.7152 + (channels[2] ?? 0) * 0.0722) > 140 ? "light" : "dark";
}
