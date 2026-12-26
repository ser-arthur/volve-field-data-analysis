import url from "./volve.json?url";

export type Values = (number | null)[];
export type Span = [number, number];

export interface Table {
  first: number;
  [column: string]: number | string | Values;
}

export interface WellEvent {
  start: number;
  end: number;
  suspect: boolean;
  tag: string;
  label: string;
  when: string;
  note: string;
}

/** A well's life in one role. F-5 has two: it injected water, then produced. */
export interface Life {
  well: string;
  role: "producer" | "injector";
  label: string;
  start: number;
  end: number;
  daily: Table;
  monthly: Table;
  stops: Span[];
  events: WellEvent[];
  gauge_failed: number | null;
}

export interface ShutInPeriod {
  well: string;
  start: number;
  end: number;
  readings: number;
  before: number | null;
  last_day: number;
}

export interface Volve {
  start: number;
  end: number;
  last_complete_month: number;
  colours: Record<string, string> & { wells: Record<string, string> };
  field: {
    daily: Table;
    monthly: Table;
    stops: Span[];
    arrivals: Record<string, number>;
    half_water: number;
    shared_gor: Span[];
    efficiency: Record<string, number>;
    rate_against_cumulative: Record<string, { month: number[]; cum_oil: number[]; rate: number[] }>;
  };
  wells: Life[];
  pressure: {
    flowing: Record<string, { day: number[]; dhp: number[] }>;
    shut_in: Record<string, { day: number[]; dhp: number[]; stable: number[] }>;
    periods: ShutInPeriod[];
  };
  text: Record<string, any>;
}

export async function load(): Promise<Volve> {
  const response = await fetch(url);
  if (!response.ok) throw new Error(`The data file could not be loaded (${response.status}).`);
  return response.json();
}
