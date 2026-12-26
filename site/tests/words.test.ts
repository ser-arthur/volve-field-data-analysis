import { expect, test } from "vitest";
import { buildUpSentence } from "../src/words";

const speed = { well: "F-11", periods: 3, secondDay: 6.32, thirdDay: 2.32, longest: 5 };

test("the build-up sentence says when a well levels off within a day", () => {
  expect(buildUpSentence({ ...speed, well: "F-12", periods: 5, secondDay: 0.34, thirdDay: 0.28 })).toBe(
    "From the first to the second full day shut in, F-12's pressure rose by a median of 0.34 bar over 5 " +
      "shut-in periods: it levels off within a day.",
  );
});

test("the build-up sentence gives the rise on the second and third days", () => {
  expect(buildUpSentence(speed)).toBe(
    "F-11's pressure was still rising on the second day shut in, by a median of 6.3 bar, and by 2.3 bar on the " +
      "third, over 3 shut-in periods.",
  );
  expect(buildUpSentence({ ...speed, periods: 1, thirdDay: NaN })).toBe(
    "F-11's pressure was still rising on the second day shut in, by a median of 6.3 bar, over 1 shut-in period.",
  );
});

test("there is no build-up sentence without a second day", () => {
  expect(buildUpSentence({ ...speed, secondDay: NaN })).toBeNull();
});
