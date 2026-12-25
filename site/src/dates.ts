/** Days are counted from 1 January 1970 and months from January 1970, as in the exported data. */

const MS_PER_DAY = 86_400_000;
const MONTHS = [
  "January",
  "February",
  "March",
  "April",
  "May",
  "June",
  "July",
  "August",
  "September",
  "October",
  "November",
  "December",
];

export const dayOf = (year: number, month = 0, date = 1): number => Date.UTC(year, month, date) / MS_PER_DAY;
export const monthStart = (month: number): number => dayOf(1970, month);
export const monthEnd = (month: number): number => monthStart(month + 1) - 1;
export const monthMiddle = (month: number): number => (monthStart(month) + monthStart(month + 1)) / 2;

const parts = (day: number) => {
  const date = new Date(day * MS_PER_DAY);
  return { year: date.getUTCFullYear(), month: date.getUTCMonth(), date: date.getUTCDate() };
};

export const yearOf = (day: number): number => parts(day).year;
export const monthOf = (day: number): number => {
  const { year, month } = parts(day);
  return (year - 1970) * 12 + month;
};

export const toIso = (day: number): string => new Date(day * MS_PER_DAY).toISOString().slice(0, 10);
export const fromIso = (iso: string): number => Date.parse(iso) / MS_PER_DAY;

/** 12 Feb 2008 */
export function shortDay(day: number): string {
  const { year, month, date } = parts(day);
  return `${date} ${MONTHS[month].slice(0, 3)} ${year}`;
}

/** 12 February 2008 */
export function longDay(day: number): string {
  const { year, month, date } = parts(day);
  return `${date} ${MONTHS[month]} ${year}`;
}

/** Feb 2008 */
export const shortMonth = (month: number): string =>
  `${MONTHS[month % 12].slice(0, 3)} ${1970 + Math.floor(month / 12)}`;

/** February 2008 */
export const longMonth = (month: number): string => `${MONTHS[month % 12]} ${1970 + Math.floor(month / 12)}`;
