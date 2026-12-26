import { readFileSync } from "node:fs";
import { describe, expect, test } from "vitest";
import type { Volve } from "../src/data";
import { buildUpSpeed, headline, rateByYear, sameDayPairs, summary, totals } from "../src/measures";
import { buildUpSentence } from "../src/words";

const read = (path: string) => JSON.parse(readFileSync(new URL(path, import.meta.url), "utf8"));
const data: Volve = read("../src/volve.json");
const ranges: Record<string, any> = read("./expected.json");

/** Compares every value named in `expected`. A missing number is null there and NaN in the browser. */
function check(found: any, expected: any, where = ""): void {
  for (const [name, value] of Object.entries<any>(expected)) {
    const at = `${where}.${name}`;
    if (value === null) expect(found[name] ?? NaN, at).toBeNaN();
    else if (typeof value !== "number") expect(found[name], at).toEqual(value);
    else expect(Math.abs(found[name] - value), at).toBeLessThanOrEqual(1e-4 * Math.max(1, Math.abs(value)));
  }
}

function checkRows(found: any[], expected: any[], where: string): void {
  expect(found.length, where).toBe(expected.length);
  expected.forEach((row, i) => check(found[i], row, `${where}[${i}]`));
}

const byName = (rows: any[], ...names: string[]) =>
  [...rows].sort((a, b) => names.reduce((order, name) => order || a[name].localeCompare(b[name]), 0));

describe.each(Object.entries(ranges))("%s matches the analysis package", (_, expected) => {
  const { from, to } = expected;

  test("headline figures", () => {
    check(totals(data, from, to), expected.totals, "totals");
    const { month, ...figures } = expected.headline;
    const found = headline(data, from, to);
    expect(found.month).toBe(month);
    check(found, figures);
  });

  test("every well's volume, uptime and rate", () => {
    data.wells.forEach((life, i) => {
      const found = summary(life, from, to);
      if (expected.summaries[i] === null) expect(found).toBeNull();
      else check(found, expected.summaries[i], life.label);
    });
  });

  test("oil rate while flowing, by year", () => {
    const found = data.wells
      .filter((life) => life.role === "producer")
      .flatMap((life) => rateByYear(life, from, to).map((row) => ({ well: life.well, ...row })));
    checkRows(found, expected.rateByYear, "rateByYear");
  });

  test("build-up speeds and the sentence about them", () => {
    const periods = data.pressure.periods.filter((p) => p.start >= from && p.start <= to);
    const found = buildUpSpeed(data.pressure, periods).map((s) => ({
      ...s,
      sentence: buildUpSentence(s) ?? NaN,
    }));
    checkRows(byName(found, "well"), byName(expected.buildUpSpeed, "well"), "buildUpSpeed");
  });

  test("wells shut in on the same day", () => {
    const found = sameDayPairs(data.pressure, from, to);
    checkRows(byName(found, "a", "b"), byName(expected.sameDay, "a", "b"), "sameDay");
  });
});
