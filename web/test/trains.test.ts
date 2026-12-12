import { describe, expect, it } from "vitest";
import { validateFeeds, validateNetwork } from "../src/data";
import { coverage, decodeVehiclePositions, feedUrl, learn, matchVehicles, parseBartEtd } from "../src/live";
import { clockText, departures, fillUncovered, headwayAt, localClock, trainsAt } from "../src/sim";
import { buildPaths, metres, place, project } from "../src/track";

// A –10 min– B –5 min– C, with a detour on the built track of A–B
const net = validateNetwork(
  {
    name: "t",
    stations: [["S_A", 0], ["S_B", 0.1], ["S_C", 0.15]].map(([id, lon]) => ({ id, name: id, lon, lat: 37 })),
    lines: [{ id: "S_1", name: "BART Yellow", routes: ["S_1", "S_2"], stations: ["S_A", "S_B", "S_C"], seg_time_s: [600, 300], headway_peak_min: 10, headway_offpeak_min: 15 }],
  },
  "t",
);
const geom = { "S_A|S_B": [[0, 37], [0.05, 37.02], [0.1, 37]] as [number, number][] };
const [p] = buildPaths(net, geom);

describe("track", () => {
  it("follows built track where it is known", () => {
    expect(p.coords).toHaveLength(4);
    expect(p.stationM[1]).toBeGreaterThan(metres([0, 37], [0.1, 37]));
    expect(p.runS).toBe(900);
  });
  it("places trains in both directions and stops them at the ends", () => {
    expect(place(p, 1, 0).lngLat).toEqual([0, 37]);
    expect(place(p, 1, 9e9).lngLat[0]).toBeCloseTo(0.15);
    expect(place(p, -1, 0).lngLat[0]).toBeCloseTo(0.15);
    expect(place(p, -1, 900).lngLat[0]).toBeCloseTo(0);
    expect(place(p, -1, 150)).toMatchObject({ from: 2, to: 1 });
    expect(place(p, -1, 150).bearing).toBeCloseTo(270, 0);
    expect(place(p, 1, 750)).toMatchObject({ from: 1, to: 2 });
    expect(place(p, 1, 605).lngLat[0]).toBeCloseTo(0.1); // standing at B
  });
  it("snaps a reported position back to the timetable scale", () => {
    const q = project(p, [0.125, 37.001]);
    expect(q.s).toBeCloseTo(750, -1);
    expect(q.off).toBeGreaterThan(90);
    expect(q.off).toBeLessThan(130);
  });
});

describe("simulated timetable", () => {
  const l = p.line;
  it("uses each network's own headways by time of day", () => {
    expect(headwayAt(l, 8 * 3600)).toBe(10);
    expect(headwayAt(l, 12 * 3600)).toBe(15);
    expect(headwayAt(l, 3 * 3600)).toBeNull();
    const d = departures(l, 1);
    const peak = d.filter((t) => t >= 6.5 * 3600 && t < 8.5 * 3600);
    expect(peak[1] - peak[0]).toBe(600);
  });
  it("has about 2 × run time ÷ headway trains on the road", () => {
    expect(trainsAt(p, 8 * 3600).length).toBeGreaterThanOrEqual(2);
    expect(trainsAt(p, 8 * 3600).length).toBeLessThanOrEqual(4);
    expect(trainsAt(p, 3 * 3600)).toHaveLength(0);
  });
  it("lets the last trains finish after midnight", () => {
    const last = Math.max(...departures(l, 1));
    expect(trainsAt(p, last + 300 - (last + 300 >= 86400 ? 86400 : 0)).some((t) => t.dir === 1)).toBe(true);
  });
  it("thins and slows trains when the live system does", () => {
    const full = departures(l, 1).length;
    expect(departures(l, 1, 0.5).length / full).toBeCloseTo(0.5, 1);
    const t = 12 * 3600;
    const xs = (pace: number) => trainsAt(p, t, { pace, service: 1 }).map((q) => q.x);
    expect(Math.max(...xs(0.6))).toBeLessThanOrEqual(900);
    expect(xs(0.6).length).toBeGreaterThanOrEqual(xs(1.2).length);
  });
});

describe("extending live trains over track that does not exist yet", () => {
  // the feed covers A–B (0–600 s); B–C is the proposed extension
  const live = [{ key: "a", dir: 1 as const, x: 500 }, { key: "b", dir: -1 as const, x: 500 }];
  const f = fillUncovered(p, live, [0, 600], 300);
  it("only adds trains outside the covered part", () => {
    expect(f.map((t) => [t.dir, t.x])).toEqual([[1, 800], [-1, 200]]);
  });
  it("adds nothing when the feed covers the line", () => {
    expect(fillUncovered(p, live, [0, 900], 300)).toEqual([]);
  });
  it("finds the covered part from the stations in common", () => {
    expect(coverage({ ...p.line, stations: ["S_B", "S_A"] }, p)).toEqual([0, 600]);
    expect(coverage({ ...p.line, stations: ["Z"] }, p)).toBeNull();
  });
});

// ------------------------------------------------------------------ GTFS-Realtime
const varint = (n: number): number[] => (n < 128 ? [n] : [(n % 128) | 128, ...varint(Math.floor(n / 128))]);
const len = (f: number, b: number[]) => [...varint(f * 8 + 2), ...varint(b.length), ...b];
const str = (f: number, s: string) => len(f, [...new TextEncoder().encode(s)]);
const int = (f: number, n: number) => [...varint(f * 8), ...varint(n)];
const flt = (f: number, n: number) => [...varint(f * 8 + 5), ...new Uint8Array(new Float32Array([n]).buffer)];
const vehicle = (id: string, route: string, lon: number, lat: number, dir: number | null, ts: number) =>
  len(2, [
    ...str(1, `e${id}`),
    ...len(4, [...len(1, [...str(1, "trip"), ...str(5, route), ...(dir == null ? [] : int(6, dir))]), ...len(2, [...flt(1, lat), ...flt(2, lon), ...flt(3, 90)]), ...int(5, ts), ...len(8, [...str(1, id), ...str(2, `car ${id}`)])]),
  ]);
const [feed] = validateFeeds([{ id: "f", name: "F", kind: "gtfs_rt", url: "https://example.org/v.pb?x=1", key_param: "key", id_prefix: "S_" }]);

describe("GTFS-Realtime", () => {
  const now = 1_800_000_000_000;
  const ts = now / 1000 - 20;
  const buf = new Uint8Array([...len(1, str(1, "2.0")), ...vehicle("7", "2", 0.125, 37, 1, ts), ...vehicle("8", "1", 0.05, 37.02, null, ts), ...vehicle("9", "99", 0.05, 37, 0, ts), ...vehicle("10", "1", 3, 37, 0, ts)]);
  it("decodes vehicle positions", () => {
    const v = decodeVehiclePositions(buf);
    expect(v).toHaveLength(4);
    expect(v[0]).toMatchObject({ id: "7", label: "car 7", routeId: "2", direction: 1, timestamp: ts });
    expect(v[0].lon).toBeCloseTo(0.125, 5);
  });
  it("rejects something that is not a feed", () => {
    expect(() => decodeVehiclePositions(new TextEncoder().encode("<html>error</html>"))).toThrow();
  });
  it("matches by route, snaps to the track, and drops strangers", () => {
    const t = matchVehicles(feed, decodeVehiclePositions(buf), [p], new Map(), now);
    expect(t.map((x) => x.id)).toEqual(["f:7", "f:8"]); // unknown route and off-track vehicles are dropped
    expect(t[0].dir).toBe(-1);
    expect(t[0].x).toBeCloseTo(150, -1);
    expect(t[1].dir).toBe(1); // from its bearing
    expect(t[1].at).toBe(now - 20000);
  });
  it("puts the key in the query, encoded", () => {
    expect(feedUrl(feed, "a b&c")).toBe("https://example.org/v.pb?x=1&key=a%20b%26c");
    expect(feedUrl(feed, null)).toBe("https://example.org/v.pb?x=1");
  });
  it("only accepts https feeds of known kinds", () => {
    expect(validateFeeds([{ id: "a", kind: "gtfs_rt", url: "http://x" }, { id: "b", kind: "other", url: "https://x" }, null])).toEqual([]);
  });
});

describe("BART countdowns", () => {
  const est = (minutes: string, extra = {}) => ({ minutes, color: "YELLOW", direction: "South", length: "8", delay: "60", cancelflag: "0", ...extra });
  const json = {
    root: {
      station: [
        { abbr: "B", etd: [{ abbreviation: "C", estimate: [est("2"), est("12")] }, { abbreviation: "A", estimate: [est("Leaving")] }] },
        { abbr: "C", etd: [{ abbreviation: "C", estimate: [est("1")] }] },
      ],
    },
  };
  // at C the same two trains are 7 and 17 minutes away
  json.root.station[1] = { abbr: "C", etd: [{ abbreviation: "A", estimate: [est("4")] }] } as any;
  const t = parseBartEtd({ ...feed, kind: "bart_etd", id: "bart" }, json, [p], 0);
  it("places each train the countdown's number of scheduled minutes before the station", () => {
    const south = t.filter((x) => x.dir === 1);
    expect(south.map((x) => x.x)).toEqual([480]); // 600 − 2 min; the second is still 12 min from B, not yet out of A
    expect(south[0]).toMatchObject({ delayS: 60, label: "8 cars", inferred: true });
    expect(t.filter((x) => x.dir === -1).map((x) => x.x)).toEqual([300]); // leaving B; C's train has not left
  });
  it("counts a train announced at two stations once", () => {
    const two = { root: { station: [{ abbr: "B", etd: [{ abbreviation: "C", estimate: [est("2")] }] }, { abbr: "C", etd: [] }] } };
    const three = buildPaths(validateNetwork({ name: "u", stations: [["S_A", 0], ["S_B", 0.1], ["S_C", 0.15], ["S_D", 0.2]].map(([id, lon]) => ({ id, name: id, lon, lat: 37 })), lines: [{ id: "S_1", name: "Yellow", stations: ["S_A", "S_B", "S_C", "S_D"], seg_time_s: [600, 300, 300], headway_peak_min: 10 }] }, "u"), {});
    (two.root.station[0] as any).etd[0].abbreviation = "D";
    (two.root.station[1] as any).etd = [{ abbreviation: "D", estimate: [est("7"), est("17")] }];
    expect(parseBartEtd({ ...feed, kind: "bart_etd" }, two, three, 0).map((x) => x.x)).toEqual([480]);
  });
  it("survives an empty or malformed answer", () => {
    expect(parseBartEtd(feed, {}, [p], 0)).toEqual([]);
    expect(parseBartEtd(feed, { root: { station: [{}] } }, [p], 0)).toEqual([]);
  });
});

describe("learning from live trains", () => {
  const tr = (id: number, x: number, at: number, inferred = false) => ({ id: `${id}`, lineId: "L", dir: 1 as const, x, at, delayS: null, label: null, inferred });
  it("measures pace from reported positions and service from counts", () => {
    const c = learn([0, 1, 2, 3, 4, 5].map((i) => tr(i, i * 100, 0)), [0, 1, 2, 3, 4, 5].map((i) => tr(i, i * 100 + 24, 30000)), new Map([["L", 8]]))!;
    expect(c.pace).toBeCloseTo(0.8);
    expect(c.service).toBeCloseTo(0.75);
  });
  it("takes no pace from inferred positions, and says nothing without evidence", () => {
    expect(learn([tr(1, 0, 0, true)], [tr(1, 5, 30000, true)], new Map([["L", 1]]))).toEqual({ pace: 1, service: 1 });
    expect(learn([], [], new Map([["L", 4]]))).toBeNull();
  });
});

it("reads the region's clock, not the visitor's", () => {
  const t = Date.UTC(2026, 11, 12, 16, 4, 48); // a Saturday
  expect(localClock("America/Los_Angeles", t)).toEqual({ t: 8 * 3600 + 4 * 60 + 48, weekday: false });
  expect(clockText(8 * 3600 + 240)).toBe("8:04 am");
  expect(clockText(86400 + 60)).toBe("12:01 am");
});
