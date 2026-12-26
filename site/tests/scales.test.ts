import { expect, test } from "vitest";
import { dayOf } from "../src/dates";
import { axisLabels, linearTicks, timeTicks } from "../src/scales";

const labels = (from: number, to: number, width: number) => timeTicks([from, to], width).map((t) => t.label);

test("value axes use round steps, one unit and one decimal place", () => {
  expect(linearTicks([0, 9100], 5)).toEqual([0, 2000, 4000, 6000, 8000]);
  expect(axisLabels([0, 5000, 10000])).toEqual(["0", "5k", "10k"]);
  expect(axisLabels([0, 500_000, 1_000_000])).toEqual(["0", "0.5M", "1.0M"]);
  expect(axisLabels([282.5, 283, 283.5])).toEqual(["282.5", "283.0", "283.5"]);
});

test("time axes give years, months or days, and the year once", () => {
  expect(labels(dayOf(2012), dayOf(2017), 900)).toEqual(["2012", "2013", "2014", "2015", "2016"]);
  expect(labels(dayOf(2014, 9), dayOf(2015, 2), 900)).toEqual(["Oct 2014", "Nov", "Dec", "Jan 2015", "Feb"]);
  expect(labels(dayOf(2010, 5, 24), dayOf(2010, 5, 28), 900)).toEqual([
    "24 Jun 2010",
    "25 Jun",
    "26 Jun",
    "27 Jun",
  ]);
});

test("a narrow time axis has fewer labels", () => {
  expect(labels(dayOf(2008), dayOf(2017), 200)).toEqual(["2008", "2010", "2012", "2014", "2016"]);
});
