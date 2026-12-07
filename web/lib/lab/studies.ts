import {
  INDICATOR_META,
  isIndicatorName,
  resolveParams,
  type IndicatorName,
} from "@/lib/indicators/catalogue";
import { CHART_STUDIES_KEY } from "@/lib/prefs";

/**
 * Chart studies: overlays and oscillators the reader adds for their own eye.
 *
 * A study is never part of the run. It is stored in browser preferences rather
 * than in the strategy document, so it cannot change what the engine evaluates
 * and cannot be mistaken for a rule.
 */

export interface Study {
  id: string;
  name: IndicatorName;
  params: Record<string, number>;
}

export const STUDIES_KEY = CHART_STUDIES_KEY;
export const MAX_STUDIES = 6;

export function studyId(name: IndicatorName, params: Record<string, number>): string {
  return `${name}|${JSON.stringify(params)}`;
}

export function createStudy(name: IndicatorName, params?: Record<string, number>): Study {
  const resolved = resolveParams(name, params ?? {});
  return { id: studyId(name, resolved), name, params: resolved };
}

export function describeStudy(study: Study): string {
  const meta = INDICATOR_META[study.name];
  const values = meta.params.map((spec) => study.params[spec.name] ?? spec.fallback);
  return `${meta.displayName} ${values.join(" ")}`.trim();
}

export function parseStudies(raw: string): Study[] {
  if (raw.trim() === "") return [];
  try {
    const parsed: unknown = JSON.parse(raw);
    if (!Array.isArray(parsed)) return [];
    const studies: Study[] = [];
    for (const item of parsed) {
      if (item === null || typeof item !== "object") continue;
      const record = item as { name?: unknown; params?: unknown };
      if (typeof record.name !== "string" || !isIndicatorName(record.name)) continue;
      const params: Record<string, number> = {};
      if (record.params !== null && typeof record.params === "object") {
        for (const [key, value] of Object.entries(record.params as Record<string, unknown>)) {
          if (typeof value === "number" && Number.isFinite(value)) params[key] = value;
        }
      }
      const study = createStudy(record.name, params);
      if (!studies.some((existing) => existing.id === study.id)) studies.push(study);
      if (studies.length >= MAX_STUDIES) break;
    }
    return studies;
  } catch {
    return [];
  }
}

export function serialiseStudies(studies: readonly Study[]): string {
  return JSON.stringify(studies.map((study) => ({ name: study.name, params: study.params })));
}
