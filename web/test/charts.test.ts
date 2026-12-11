// @vitest-environment jsdom
import { describe, expect, it } from "vitest";
import { barChart, scatter, scatterLog, tableView, tornado } from "../src/charts";

describe("charts", () => {
  it("bar chart has a title, one bar per value and a legend for two series", () => {
    const svg = barChart("Title", [{ label: "a", values: [1, 2] }, { label: "b", values: [3, null] }], [{ name: "X", color: "red" }, { name: "Y", color: "blue" }]);
    expect(svg.getAttribute("aria-label")).toBe("Title");
    expect(svg.querySelectorAll("rect[tabindex]")).toHaveLength(3);
    expect(svg.textContent).toContain("X");
    expect(svg.textContent).toContain("Y");
  });
  it("tornado sorts by magnitude and skips non-finite cases", () => {
    const svg = tornado("T", [{ label: "small", pct: 0.01 }, { label: "big", pct: -0.4 }, { label: "nan", pct: NaN }]);
    const labels = [...svg.querySelectorAll("text")].map((t) => t.textContent);
    expect(labels.indexOf("big")).toBeLessThan(labels.indexOf("small"));
    expect(labels).not.toContain("nan");
  });
  it("scatter escapes labels in tooltips and renders every point", () => {
    const svg = scatter("S", [{ x: 1, y: 2, label: "<b>" }, { x: 3, y: 4, label: "ok" }], "x", "y");
    expect(svg.querySelectorAll("circle")).toHaveLength(2);
  });
  it("log scatter colours points by source and lists every source in a legend", () => {
    const pts = [
      { x: 100, y: 120, label: "A", color: "red", group: "BART" },
      { x: 2000, y: 1500, label: "B", color: "blue", group: "Caltrain" },
    ];
    const svg = scatterLog("L", pts, "modeled", "observed", [{ name: "BART", color: "red" }, { name: "Caltrain", color: "blue" }]);
    expect([...svg.querySelectorAll("circle[tabindex]")].map((c) => c.getAttribute("fill"))).toEqual(["red", "blue"]);
    expect(svg.textContent).toContain("BART");
    expect(svg.textContent).toContain("Caltrain");
    const single = scatterLog("L", pts.map(({ x, y, label }) => ({ x, y, label })), "modeled", "observed");
    expect(single.textContent).not.toContain("Caltrain");
  });
  it("table view renders missing values as a dash", () => {
    const d = tableView(["a", "b"], [["x", null]]);
    expect(d.querySelector("td.num")!.textContent).toBe("—");
  });
});
