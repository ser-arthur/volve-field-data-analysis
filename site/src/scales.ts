import { dayOf, monthOf, monthStart, shortDay, shortMonth, yearOf } from "./dates";

export interface Tick {
  value: number;
  label: string;
}

/** Round steps of 1, 2 or 5 times a power of ten that give about `count` ticks inside the domain. */
export function linearTicks([low, high]: [number, number], count: number): number[] {
  const rough = (high - low) / Math.max(1, count);
  if (!(rough > 0)) return [low];
  const power = 10 ** Math.floor(Math.log10(rough));
  const step = [1, 2, 5, 10].map((m) => m * power).find((s) => s >= rough)!;
  const ticks = [];
  for (let i = Math.ceil(low / step - 1e-9); i * step <= high + step * 1e-9; i++) {
    ticks.push(Number((i * step).toPrecision(12)));
  }
  return ticks;
}

const isRound = (value: number) => Math.abs(value - Math.round(value)) < 1e-6;

/** Axis labels in one unit and to the same decimal place: 0, 5k, 10k, or 0, 0.5M, 1.0M. */
export function axisLabels(values: number[]): string[] {
  const largest = Math.max(...values.map(Math.abs));
  const [size, suffix] = largest >= 1e6 ? [1e6, "M"] : largest >= 1e4 ? [1e3, "k"] : [1, ""];
  const decimals = [0, 1].find((d) => values.every((v) => isRound((v / size) * 10 ** d))) ?? 2;
  return values.map((value) => (value === 0 ? "0" : `${fixed(value / size, decimals)}${suffix}`));
}

/** 1,507 or 80.2, and a dash where there is no value. */
export const fixed = (value: number, decimals = 0): string =>
  Number.isFinite(value)
    ? value.toLocaleString("en-GB", { minimumFractionDigits: decimals, maximumFractionDigits: decimals })
    : "–";

const YEAR_WIDTH = 38;
const MONTH_WIDTH = 50;
const DAY_WIDTH = 74;

/** Year, month or day ticks, as many as their labels leave room for. The domain ends as its last day does. */
export function timeTicks([from, to]: [number, number], width: number): Tick[] {
  const room = Math.max(1, Math.floor(width / YEAR_WIDTH));
  const years = yearOf(to) - yearOf(from) + 1;
  const months = monthOf(to) - monthOf(from) + 1;
  const inside = (ticks: Tick[]) => ticks.filter((t) => t.value >= from && t.value < to);
  // The year is given once, on the first tick and wherever it changes.
  const shorten = (ticks: Tick[]) =>
    ticks.map((tick, i) =>
      i > 0 && yearOf(ticks[i - 1].value) === yearOf(tick.value)
        ? { ...tick, label: tick.label.replace(/ \d{4}$/, "") }
        : tick,
    );

  if (years > 3) {
    const step = Math.ceil(years / room);
    const first = yearOf(from);
    return inside(
      Array.from({ length: years }, (_, i) => first + i)
        .filter((year) => year % step === 0)
        .map((year) => ({ value: dayOf(year), label: String(year) })),
    );
  }
  if (months > 3) {
    const step = [1, 2, 3, 6, 12].find((s) => months / s <= width / MONTH_WIDTH) ?? 12;
    const starts = Array.from({ length: months }, (_, i) => monthOf(from) + i).filter((m) => m % step === 0);
    return shorten(inside(starts.map((month) => ({ value: monthStart(month), label: shortMonth(month) }))));
  }
  const days = to - from;
  const step = [1, 2, 7, 14, 28].find((s) => days / s <= width / DAY_WIDTH) ?? 28;
  const shown = Array.from({ length: Math.ceil(days / step) }, (_, i) => from + i * step);
  return shorten(shown.map((day) => ({ value: day, label: shortDay(day) })));
}
