// How far to trust the model in a region: the thresholds behind "good", "fair" and "weak".

import type { Meta } from "./data";

export const LIMITS = { commuters: [0.4, 0.2], stations: [0.75, 0.5], od: [0.75, 0.5], runtime: [0.75, 0.5] } satisfies Record<string, [number, number]> as Record<"commuters" | "stations" | "od" | "runtime", [number, number]>;
export type Grade = "g" | "f" | "w" | "none";
export const grade = (x: number | null | undefined, [hi, lo]: [number, number]): Grade => (x == null || !Number.isFinite(x) ? "none" : x >= hi ? "g" : x >= lo ? "f" : "w");

/** Station check used everywhere: without stations whose riders the data cannot contain. */
export const stationFit = (fit: any): any => {
  const sv = fit?.station_validation;
  return sv?.excluding_pattern ?? sv?.excluding_airports ?? sv?.all ?? sv;
};

/** Ridership checks that come out weak, of the ones known before the Method tab loads its data. */
export function weakChecks(meta: Meta): number {
  const f = (meta.model.fit ?? {}) as any;
  return [grade(f.weighted_r2_leave_one_county_out, LIMITS.commuters), grade(stationFit(f)?.pearson_r, LIMITS.stations)].filter((g) => g === "w").length;
}
