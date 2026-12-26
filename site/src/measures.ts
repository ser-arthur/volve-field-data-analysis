/**
 * Totals over the dates a visitor chooses. The rules match volve/field.py, volve/wells.py and
 * volve/pressure.py, and tests/measures.test.ts compares the results with theirs.
 */
import type { Life, ShutInPeriod, Table, Values, Volve } from "./data";
import { monthEnd, monthOf, monthStart, yearOf } from "./dates";

type Pressure = Volve["pressure"];

/** Adds up a daily column between two days, counting gaps as zero. */
export function total(table: Table, column: string, from: number, to: number): number {
  const values = table[column] as Values;
  let sum = 0;
  for (let i = Math.max(0, from - table.first); i <= Math.min(values.length - 1, to - table.first); i++) {
    sum += values[i] ?? 0;
  }
  return sum;
}

const ratio = (part: number, whole: number) => (whole ? part / whole : NaN);

export function median(values: number[]): number {
  const sorted = [...values].sort((a, b) => a - b);
  const middle = sorted.length >> 1;
  return sorted.length % 2 ? sorted[middle] : (sorted[middle - 1] + sorted[middle]) / 2;
}

export const lifeInside = (life: Life, from: number, to: number): [number, number] | null => {
  const first = Math.max(from, life.start);
  const last = Math.min(to, life.end);
  return first <= last ? [first, last] : null;
};

export interface Totals {
  oil: number;
  injected: number;
  vrr: number;
}

/** Oil and injected water over the range, in million Sm³, and water injected per Sm³ of oil and water produced. */
export function totals(data: Volve, from: number, to: number): Totals {
  const sum = (column: string) => total(data.field.daily, column, from, to);
  const [oil, injected] = [sum("oil"), sum("wi")];
  return { oil: oil / 1e6, injected: injected / 1e6, vrr: ratio(injected, oil + sum("water")) };
}

export interface Headline {
  from: number;
  to: number;
  month: number | null;
  oilRate: number;
  waterCut: number;
  vrr: number;
  producers: string[];
  injectors: string[];
}

/** Figures for the last complete month in the range, or for the range itself if it holds none. */
export function headline(data: Volve, from: number, to: number): Headline {
  let month: number | null = Math.min(monthOf(to), data.last_complete_month);
  if (monthEnd(month) > to) month -= 1;
  if (monthStart(month) < from) month = null;
  if (month !== null) [from, to] = [monthStart(month), monthEnd(month)];

  const daily = data.field.daily;
  const sum = (column: string) => total(daily, column, from, to);
  const liquid = sum("oil") + sum("water");
  const active = (role: Life["role"]) =>
    data.wells.filter((life) => life.role === role && wasActive(life, from, to)).map((life) => life.well);
  return {
    from,
    to,
    month,
    oilRate: sum("oil") / (to - from + 1),
    waterCut: 100 * ratio(sum("water"), liquid),
    vrr: ratio(sum("wi"), liquid),
    producers: active("producer"),
    injectors: active("injector"),
  };
}

function wasActive(life: Life, from: number, to: number): boolean {
  const { first } = life.daily;
  const hours = life.daily.hours as Values;
  const volumes = (life.role === "producer" ? ["oil", "gas", "water"] : ["wi"]).map(
    (c) => life.daily[c] as Values,
  );
  for (let i = Math.max(0, from - first); i <= Math.min(hours.length - 1, to - first); i++) {
    if ((hours[i] ?? 0) > 0 && volumes.some((v) => (v[i] ?? 0) > 0)) return true;
  }
  return false;
}

export interface Summary {
  from: number;
  to: number;
  volume: number;
  hours: number;
  uptime: number;
  rate: number;
}

/** A well's life inside the range: volume in million Sm³, uptime in %, and rate per 24 hours on stream. */
export function summary(life: Life, from: number, to: number): Summary | null {
  const inside = lifeInside(life, from, to);
  if (!inside) return null;
  const column = life.role === "producer" ? "oil" : "wi";
  const { hours, volume } = whileOnStream(life, column, ...inside);
  return {
    from: inside[0],
    to: inside[1],
    volume: total(life.daily, column, ...inside) / 1e6,
    hours,
    uptime: (100 * hours) / (24 * (inside[1] - inside[0] + 1)),
    rate: 24 * ratio(volume, hours),
  };
}

function whileOnStream(life: Life, column: string, from: number, to: number) {
  const hoursByDay = life.daily.hours as Values;
  const volumeByDay = life.daily[column] as Values;
  let hours = 0;
  let volume = 0;
  for (let day = from; day <= to; day++) {
    const i = day - life.daily.first;
    if ((hoursByDay[i] ?? 0) <= 0) continue;
    hours += hoursByDay[i]!;
    volume += volumeByDay[i] ?? 0;
  }
  return { hours, volume };
}

export interface YearRate {
  year: number;
  rate: number;
  oil: number;
  hours: number;
}

/** A producer's oil per 24 hours on stream, by calendar year. */
export function rateByYear(life: Life, from: number, to: number): YearRate[] {
  const inside = lifeInside(life, from, to);
  if (!inside) return [];
  const rows = [];
  for (let year = yearOf(inside[0]); year <= yearOf(inside[1]); year++) {
    const january = (year - 1970) * 12;
    const { hours, volume } = whileOnStream(
      life,
      "oil",
      Math.max(inside[0], monthStart(january)),
      Math.min(inside[1], monthEnd(january + 11)),
    );
    if (hours > 0) rows.push({ year, rate: (24 * volume) / hours, oil: volume, hours });
  }
  return rows;
}

export interface BuildUpPoint {
  day: number;
  date: number;
  dhp: number;
}

/** Pressure by day shut in. Day 0 is the last day flowing, when its gauge was working. */
export function buildUp(pressure: Pressure, period: ShutInPeriod): BuildUpPoint[] {
  const readings = pressure.shut_in[period.well];
  const points = readings.day
    .map((date, i) => ({ day: date - period.start + 1, date, dhp: readings.dhp[i] }))
    .filter(({ date }) => date >= period.start && date <= period.end);
  return period.before === null
    ? points
    : [{ day: 0, date: period.start - 1, dhp: period.before }, ...points];
}

export interface BuildUpSpeed {
  well: string;
  periods: number;
  secondDay: number;
  thirdDay: number;
  longest: number;
}

/** Median pressure change on the second and third day shut in, over periods with three or more readings. */
export function buildUpSpeed(pressure: Pressure, periods: ShutInPeriod[]): BuildUpSpeed[] {
  const usable = periods.filter((p) => p.readings >= 3);
  return [...new Set(usable.map((p) => p.well))].map((well) => {
    const own = usable.filter((p) => p.well === well);
    const change = (day: number) => {
      const changes = own.flatMap((period) => {
        const curve = new Map(buildUp(pressure, period).map((p) => [p.day, p.dhp]));
        return curve.has(day) && curve.has(day - 1) ? [curve.get(day)! - curve.get(day - 1)!] : [];
      });
      return changes.length ? median(changes) : NaN;
    };
    return {
      well,
      periods: own.length,
      secondDay: change(2),
      thirdDay: change(3),
      longest: Math.max(...own.map((p) => p.last_day)),
    };
  });
}

export interface Pair {
  a: string;
  b: string;
  days: number;
  median: number;
  largest: number;
  first: number;
  last: number;
}

/** Producers shut in on the same day, compared pair by pair (first well minus second, in bar). */
export function sameDayPairs(pressure: Pressure, from: number, to: number): Pair[] {
  const wells = Object.keys(pressure.shut_in);
  const byDay = new Map(
    wells.map((well) => {
      const { day, dhp } = pressure.shut_in[well];
      return [well, new Map(day.map((d, i) => [d, dhp[i]] as const).filter(([d]) => d >= from && d <= to))];
    }),
  );
  return wells.flatMap((a, i) =>
    wells.slice(i + 1).flatMap((b) => {
      const days = [...byDay.get(a)!.keys()].filter((day) => byDay.get(b)!.has(day));
      if (!days.length) return [];
      const differences = days.map((day) => byDay.get(a)!.get(day)! - byDay.get(b)!.get(day)!);
      return {
        a,
        b,
        days: days.length,
        median: median(differences),
        largest: Math.max(...differences.map(Math.abs)),
        first: Math.min(...days),
        last: Math.max(...days),
      };
    }),
  );
}
