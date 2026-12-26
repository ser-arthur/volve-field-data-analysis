import type { Table, Values } from "./data";
import { longDay, longMonth, monthMiddle, monthOf, monthStart } from "./dates";

/** The dates on show, and whether to show a value for each day or for each month. */
export interface View {
  from: number;
  to: number;
  daily: boolean;
}

/** A daily or monthly table cut to the dates on show, with points at the middle of the period they cover. */
export interface Slice {
  x: number[];
  column: (name: string) => Values;
  domain: [number, number];
  period: { span: (x: number) => [number, number]; name: (x: number) => string };
}

const DAY = {
  span: (x: number): [number, number] => [Math.floor(x), Math.floor(x) + 1],
  name: (x: number) => longDay(Math.floor(x)),
};
const MONTH = {
  span: (x: number): [number, number] => {
    const month = monthOf(Math.floor(x));
    return [monthStart(month), monthStart(month + 1)];
  },
  name: (x: number) => longMonth(monthOf(Math.floor(x))),
};

export const byDay = DAY;

export function slice(tables: { daily: Table; monthly: Table }, { from, to, daily }: View): Slice {
  const table = daily ? tables.daily : tables.monthly;
  const [first, last] = daily ? [from, to] : [monthOf(from), monthOf(to)];
  const keys = Array.from({ length: last - first + 1 }, (_, i) => first + i);
  return {
    x: keys.map((key) => (daily ? key + 0.5 : monthMiddle(key))),
    column: (name) => keys.map((key) => (table[name] as Values)[key - table.first] ?? null),
    domain: daily ? [from, to + 1] : [monthStart(first), monthStart(last + 1)],
    period: daily ? DAY : MONTH,
  };
}
