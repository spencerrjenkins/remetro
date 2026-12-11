// @vitest-environment jsdom
import { afterEach, describe, expect, it, vi } from "vitest";
import { DataError, esc, fmt, load, validateMeta, validateNetwork, weightedCdf } from "../src/data";

const net = {
  name: "n",
  title: "N",
  stations: [
    { id: "A", name: "Alpha", lon: -77, lat: 38.9, entries: 10 },
    { id: "B", name: "Beta", lon: -77.01, lat: 38.91 },
    { id: "bad", name: "No coords" },
  ],
  lines: [
    { id: "L1", stations: ["A", "B"], color: "#ff0000", boardings: 5 },
    { id: "L2", stations: ["A"] }, // too short
    { id: "L3", stations: ["A", "Z"] }, // unknown station
    { id: "L4", stations: ["B", "A"], color: "javascript:alert(1)" }, // unsafe color
  ],
  transfer_links: [{ a: "A", b: "B", walk_m: 100 }, { a: "A", b: "Z", walk_m: 1 }],
  summary: {},
};

describe("validateNetwork", () => {
  it("drops malformed stations and lines instead of crashing", () => {
    const n = validateNetwork(net, "t.json");
    expect(n.stations.map((s) => s.id)).toEqual(["A", "B"]);
    expect(n.lines.map((l) => l.id)).toEqual(["L1", "L4"]);
    expect(n.transfer_links).toHaveLength(1);
    expect(n.stations[1].entries).toBe(0);
  });
  it("never passes through a non-hex color", () => {
    expect(validateNetwork(net, "t.json").lines[1].color).toBe("#666666");
  });
  it("rejects unusable input with a DataError naming the file", () => {
    expect(() => validateNetwork(null, "x.json")).toThrow(DataError);
    expect(() => validateNetwork({ stations: [] }, "x.json")).toThrow(/x\.json/);
  });
});

describe("validateMeta", () => {
  it("requires at least one network with a safe id", () => {
    expect(() => validateMeta({ networks: [] })).toThrow(DataError);
    expect(() => validateMeta({ networks: [{ id: "../etc" }] })).toThrow(DataError);
    const m = validateMeta({ networks: [{ id: "wmata", kind: "weird" }, { id: "../x" }] });
    expect(m.networks).toHaveLength(1);
    expect(m.networks[0].kind).toBe("expansion");
    expect(m.model.scale_trips).toBe(1);
  });
});

describe("formatting", () => {
  it("formats missing values as an em dash", () => {
    for (const f of [fmt.int, fmt.k, fmt.busd, fmt.usd, fmt.two]) {
      expect(f(null)).toBe("—");
      expect(f(NaN)).toBe("—");
    }
  });
  it("uses US conventions", () => {
    expect(fmt.int(1234567)).toBe("1,234,567");
    expect(fmt.k(438000)).toBe("438k");
    expect(fmt.busd(25000)).toBe("$25B");
    expect(fmt.busd(-1500)).toBe("$-1.5B");
    expect(fmt.pct(0.256, 0)).toBe("26%");
  });
  it("escapes HTML", () => {
    expect(esc(`<img src=x onerror="a">&'`)).toBe("&lt;img src=x onerror=&quot;a&quot;&gt;&amp;&#39;");
  });
});

describe("weightedCdf", () => {
  it("is a population-weighted step function ending at 1", () => {
    const c = weightedCdf([1, 2, 3, NaN], [1, 1, 2, 5], [0, 1, 2.5, 10]);
    expect(c).toEqual([0, 0.25, 0.5, 1]);
  });
});

describe("load", () => {
  afterEach(() => vi.unstubAllGlobals());
  it("does not cache failures, so a retry refetches", async () => {
    const f = vi
      .fn()
      .mockResolvedValueOnce(new Response("{oops", { status: 200 }))
      .mockResolvedValueOnce(new Response(JSON.stringify({ ok: 1 }), { status: 200 }));
    vi.stubGlobal("fetch", f);
    await expect(load("retry.json")).rejects.toThrow(/not valid JSON/);
    await expect(load("retry.json")).resolves.toEqual({ ok: 1 });
    expect(f).toHaveBeenCalledTimes(2);
  });
  it("reports a missing file without retrying", async () => {
    const f = vi.fn().mockResolvedValue(new Response("", { status: 404 }));
    vi.stubGlobal("fetch", f);
    await expect(load("missing.json")).rejects.toThrow(/remetro export/);
    expect(f).toHaveBeenCalledTimes(1);
  });
  it("retries transient server errors", async () => {
    const f = vi
      .fn()
      .mockResolvedValueOnce(new Response("", { status: 503 }))
      .mockResolvedValueOnce(new Response("[1]", { status: 200 }));
    vi.stubGlobal("fetch", f);
    await expect(load("flaky.json")).resolves.toEqual([1]);
    expect(f).toHaveBeenCalledTimes(2);
  });
});
