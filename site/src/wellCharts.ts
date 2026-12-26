import type { Row, Series, Spec } from "./chart";
import type { Life, ShutInPeriod, Values, Volve } from "./data";
import { longDay, monthStart, shortDay } from "./dates";
import {
  arrivalMark,
  bandOf,
  LOG_TICKS,
  PERCENT_RANGE,
  PERCENT_TICKS,
  phasePanels,
  producedPanels,
  reader,
  sharedGorBand,
} from "./fieldCharts";
import { buildUp, lifeInside, rateByYear } from "./measures";
import { fixed } from "./scales";
import { byDay, slice, type Slice, type View } from "./slice";

const SHUT_IN_COLOUR = "#33353b";
const DASHES = ["", "2 4", "8 4", "8 4 2 4"];

const wellStops = (data: Volve, life: Life, s: Slice) => ({
  name: "Well shut in 5+ days",
  spans: bandOf(life.stops, s.domain),
  fill: data.colours.stop_fill,
  swatch: "rgb(100 110 125)",
});

const eventsInside = (life: Life, { from, to }: View) =>
  life.events.filter((e) => e.end >= from && e.start <= to);

/** `view` runs over the part of the well's life inside the chosen dates, in every chart of one well. */
export function wellProduction(data: Volve, life: Life, view: View): Spec {
  const s = slice(life, view);
  const arrival = data.field.arrivals[life.well];
  return {
    describe: `Oil, water and gas produced by ${life.well} over time`,
    height: { wide: 540, narrow: 430 },
    domain: s.domain,
    period: s.period,
    panels: producedPanels(data, s),
    marks: [
      ...(arrival !== undefined && monthStart(arrival) >= view.from && monthStart(arrival) <= view.to
        ? [{ ...arrivalMark(data, life.well, arrival), label: "Water cut 5%" }]
        : []),
      ...eventsInside(life, view).map((event) => ({
        name: "Event described below",
        x: Math.max(event.start, view.from) + 0.5,
        label: event.tag,
        colour: data.colours.event,
        symbol: "diamond" as const,
        note: event.label,
      })),
    ],
    bands: [wellStops(data, life, s)],
  };
}

export function wellPhase(data: Volve, life: Life, view: View): Spec {
  const s = slice(life, view);
  return {
    describe: `Water cut and gas-oil ratio of ${life.well} over time`,
    height: { wide: 500, narrow: 420 },
    domain: s.domain,
    period: s.period,
    panels: phasePanels(data, s),
    bands: [sharedGorBand(data, s), wellStops(data, life, s)],
  };
}

function cumulativeOil(life: Life, view: View, s: Slice): Values {
  if (!view.daily) return s.column("cum_oil");
  let sum = 0;
  const running = (life.daily.oil as Values).map((v) => (sum += v ?? 0) / 1e6);
  return running.slice(view.from - life.daily.first, view.to - life.daily.first + 1);
}

export function cutAgainstCumulative(data: Volve, life: Life, view: View): Spec {
  const s = slice(life, view);
  const cut = s.column("water_cut");
  const oil = cumulativeOil(life, view, s);
  const shown = cut.flatMap((v, i) => (v === null || oil[i] === null ? [] : [i]));
  const x = shown.map((i) => oil[i]!);
  const y = shown.map((i) => cut[i]!);
  const name = (i: number) => s.period.name(s.x[shown[i]]);
  const read = (i: number) => `Water cut ${fixed(y[i], 1)}% after ${fixed(x[i], 2)} million Sm³ of oil`;

  // A suspect volume is marked on its own dates, and a change in the well at the first point after it.
  const marked = eventsInside(life, view).flatMap((event) => {
    const spans = shown.map((at) => s.period.span(s.x[at]));
    const next = spans.findIndex(([start]) => start > event.end);
    if (!event.suspect) return next < 0 ? [] : [{ i: next, event }];
    return spans.flatMap(([start, end], i) =>
      start <= event.end && end > event.start ? [{ i, event }] : [],
    );
  });
  const series: Series[] = [
    {
      name: life.well,
      kind: "line",
      points: true,
      unlisted: true,
      colour: data.colours.wells[life.well],
      x,
      y,
      title: name,
      read,
    },
  ];
  if (marked.length) {
    series.push({
      name: "Event described above",
      kind: "dots",
      colour: data.colours.event,
      open: marked.map(() => true),
      ring: true,
      x: marked.map(({ i }) => x[i]),
      y: marked.map(({ i }) => y[i]),
      title: (m) => name(marked[m].i),
      read: (m) => marked[m].event.label,
    });
  }
  const [low, high] = [x[0] ?? 0, x[x.length - 1] ?? 1];
  const pad = (high - low) * 0.03 || 0.01;
  return {
    describe: `Water cut of ${life.well} against the oil it has produced so far`,
    height: { wide: 420, narrow: 330 },
    domain: [low - pad, high + pad],
    xTitle: "Oil the well has produced so far (million Sm³)",
    pointwise: true,
    panels: [{ title: "Water cut (%)", range: PERCENT_RANGE, ticks: PERCENT_TICKS, series }],
  };
}

const daysBetween = (from: number, to: number) => Array.from({ length: to - from + 1 }, (_, i) => from + i);

export function wellPressure(data: Volve, life: Life, { from, to }: View): Spec | null {
  const flowing = data.pressure.flowing[life.well];
  const shutIn = data.pressure.shut_in[life.well];
  const days = daysBetween(from, to);
  const byDate = new Map(flowing?.day.map((d, i) => [d, flowing.dhp[i]]));
  const line = days.map((d) => byDate.get(d) ?? null);
  const readings = (stable: number) =>
    (shutIn?.day ?? []).flatMap((d, i) =>
      d >= from && d <= to && shutIn.stable[i] === stable ? [{ day: d, dhp: shutIn.dhp[i] }] : [],
    );
  if (!line.some((v) => v !== null) && !readings(0).length && !readings(1).length) return null;

  const dots = (name: string, stable: number): Series => {
    const points = readings(stable);
    const y = points.map((p) => p.dhp);
    return {
      name,
      kind: "dots",
      colour: data.colours.shut_in,
      open: points.map(() => !stable),
      ring: !stable,
      x: points.map((p) => p.day + 0.5),
      y,
      read: reader(y, " bar", 1),
    };
  };
  const hours = days.map((d) => (life.daily.hours as Values)[d - life.daily.first] ?? 0);
  const failed = life.gauge_failed;
  return {
    describe: `Downhole pressure of ${life.well} by day, with its hours on stream`,
    height: { wide: 520, narrow: 420 },
    domain: [from, to + 1],
    period: byDay,
    panels: [
      {
        title: "Downhole pressure (bar)",
        share: 0.7,
        range: "around",
        series: [
          {
            name: "Flowing all day",
            kind: "line",
            colour: data.colours.wells[life.well],
            width: 1.4,
            x: days.map((d) => d + 0.5),
            y: line,
            read: reader(line, " bar", 1),
          },
          dots("Shut in, stabilised", 1),
          dots("Shut in, still changing", 0),
        ],
      },
      hoursPanel(
        data,
        days.map((d) => d + 0.5),
        hours,
      ),
    ],
    bands:
      failed !== null && failed <= to
        ? [
            {
              name: "Gauge failed, no readings",
              spans: [[Math.max(failed, from), to + 1]],
              fill: data.colours.failed_fill,
              swatch: "rgb(248 113 113 / .6)",
              panel: 0,
            },
          ]
        : [],
  };
}

const hoursPanel = (data: Volve, x: number[], hours: number[]): Spec["panels"][number] => ({
  title: "Hours on stream each day",
  share: 0.3,
  range: [0, 25.5],
  ticks: [0, 12, 24],
  series: [
    {
      name: "Hours on stream",
      kind: "bars",
      colour: data.colours.reference,
      x,
      y: hours,
      read: reader(hours, " h", 1),
    },
  ],
});

export function injection(data: Volve, life: Life, view: View): Spec {
  const s = slice(life, view);
  const injected = s.column("wi");
  const hours = s.column("hours");
  const inLife = view.daily ? [] : s.column("days");
  const uptime = hours.map((h, i) => (100 * (h ?? 0)) / (24 * (inLife[i] ?? 1)));
  return {
    describe: `Water injected by ${life.well} over time`,
    height: { wide: 480, narrow: 400 },
    domain: s.domain,
    period: s.period,
    panels: [
      {
        title: "Water injected (Sm³/d)",
        share: 0.7,
        range: "zero",
        series: [
          {
            name: "Water injected",
            kind: "area",
            colour: data.colours.injection,
            x: s.x,
            y: injected,
            read: reader(injected, " Sm³/d"),
          },
        ],
      },
      view.daily
        ? hoursPanel(
            data,
            s.x,
            hours.map((h) => h ?? 0),
          )
        : {
            title: "Share of the month's hours on stream (%)",
            share: 0.3,
            range: PERCENT_RANGE,
            ticks: [0, 50, 100],
            series: [
              {
                name: "Hours on stream",
                kind: "bars",
                colour: data.colours.reference,
                barWidth: 27,
                x: s.x,
                y: uptime,
                read: reader(uptime, "%"),
              },
            ],
          },
    ],
    bands: [wellStops(data, life, s)],
  };
}

const producers = (data: Volve) => data.wells.filter((life) => life.role === "producer");

/** One line per producer. `field` adds the field's own values as a dashed line. */
function byWell(
  data: Volve,
  view: View,
  column: string,
  unit: string,
  decimals: number,
  field: boolean,
): Spec {
  const whole = slice(data.field, view);
  const series: Series[] = producers(data).flatMap((life) => {
    const inside = lifeInside(life, view.from, view.to);
    if (!inside) return [];
    const s = slice(life, { ...view, from: inside[0], to: inside[1] });
    const y = s.column(column);
    return {
      name: life.well,
      kind: "line",
      colour: data.colours.wells[life.well],
      x: s.x,
      y,
      read: reader(y, unit, decimals),
    };
  });
  if (field) {
    const y = whole.column(column);
    const { marker } = data.colours;
    series.push({
      name: "Field",
      kind: "line",
      colour: marker,
      width: 2,
      dash: "6 5",
      x: whole.x,
      y,
      read: reader(y, unit, decimals),
    });
  }
  return {
    describe: "",
    height: { wide: 420, narrow: 340 },
    domain: whole.domain,
    period: whole.period,
    selectable: true,
    panels: [{ title: "", range: "zero", series }],
  };
}

export function oilByWell(data: Volve, view: View): Spec {
  const spec = byWell(data, view, "oil", " Sm³/d", 0, false);
  spec.panels[0].title = "Oil rate (Sm³/d)";
  return { ...spec, describe: "Each producer's oil rate over time" };
}

export function cutByWell(data: Volve, view: View): Spec {
  const spec = byWell(data, view, "water_cut", "%", 1, true);
  Object.assign(spec.panels[0], { title: "Water cut (%)", range: PERCENT_RANGE, ticks: PERCENT_TICKS });
  return { ...spec, describe: "Each producer's water cut over time, with the field's" };
}

export function rateByYearChart(data: Volve, { from, to }: View): Spec | null {
  const series: Series[] = producers(data).flatMap((life) => {
    // A log scale has no place for a rate of zero.
    const rows = rateByYear(life, from, to).filter((row) => row.rate > 0);
    if (!rows.length) return [];
    return {
      name: life.well,
      kind: "line",
      points: true,
      width: 1.9,
      colour: data.colours.wells[life.well],
      x: rows.map((r) => r.year),
      y: rows.map((r) => r.rate),
      title: (i: number) => String(rows[i].year),
      read: (i: number) => `${fixed(rows[i].rate)} Sm³/d`,
    };
  });
  if (!series.length) return null;
  const years = [...new Set(series.flatMap((s) => s.x))].sort();
  return {
    describe: "Each producer's oil rate while flowing, by year",
    height: { wide: 420, narrow: 340 },
    domain: [years[0] - 0.4, years[years.length - 1] + 0.4],
    xTicks: years,
    selectable: true,
    panels: [{ title: "Oil rate while flowing (Sm³/d, log scale)", range: "log", ticks: LOG_TICKS, series }],
  };
}

const STATES: Record<string, string> = { f: "all day", p: "part of the day" };

export function activity(data: Volve, view: View): Spec {
  const rows: Row[] = data.wells.flatMap((life) => {
    const inside = lifeInside(life, view.from, view.to);
    if (!inside) return [];
    const { first } = life.daily;
    const states = (life.daily.state as string).slice(inside[0] - first, inside[1] - first + 1);
    const verb = life.role === "producer" ? "Producing" : "Injecting";
    const runs = [...states.matchAll(/f+|p+|s+/g)].map((match) => ({
      from: inside[0] + match.index,
      to: inside[0] + match.index + match[0].length,
      colour: match[0][0] === "s" ? SHUT_IN_COLOUR : data.colours.wells[life.well],
      faded: match[0][0] === "p",
      state: STATES[match[0][0]] ? `${verb} ${STATES[match[0][0]]}` : "Shut in",
    }));
    return { label: life.label, runs };
  });
  const cell = (colour: string, opacity: number) =>
    `<svg class="swatch" viewBox="0 0 18 12" aria-hidden="true"><rect x="3" width="12" height="12" rx="2" fill="${colour}" fill-opacity="${opacity}"/></svg>`;
  return {
    describe: "What each well was doing on each day",
    height: { wide: 40 + 34 * rows.length, narrow: 24 + 46 * rows.length },
    domain: [view.from, view.to + 1],
    period: byDay,
    panels: [{ title: "", range: [0, 1], series: [], rows }],
    key: [
      { name: "On stream all day", swatch: cell("#fff", 1) },
      { name: "On stream part-day", swatch: cell("#fff", 0.6) },
      { name: "Shut in", swatch: cell(SHUT_IN_COLOUR, 1) },
    ],
  };
}

export function shutInByWell(data: Volve, { from, to }: View): Spec {
  const series: Series[] = Object.entries(data.colours.wells).flatMap(([well, colour]) => {
    const all = data.pressure.shut_in[well];
    const shown = (all?.day ?? []).flatMap((d, i) => (d >= from && d <= to ? [i] : []));
    if (!shown.length) return [];
    return {
      name: well,
      kind: "dots",
      colour,
      open: shown.map((i) => !all.stable[i]),
      x: shown.map((i) => all.day[i] + 0.5),
      y: shown.map((i) => all.dhp[i]),
      title: (i: number) => `${well}, ${longDay(all.day[shown[i]])}`,
      read: (i: number) =>
        `${fixed(all.dhp[shown[i]], 1)} bar, ${all.stable[shown[i]] ? "stabilised" : "still changing"}`,
    };
  });
  const white = data.colours.shut_in;
  const ring = (open: string) =>
    `<svg class="swatch" viewBox="0 0 18 12" aria-hidden="true"><circle cx="9" cy="6" r="3.8" ${open}/></svg>`;
  return {
    describe: "Pressure readings taken while each producer was shut in",
    height: { wide: 440, narrow: 360 },
    domain: [from, to + 1],
    period: byDay,
    pointwise: true,
    selectable: true,
    panels: [{ title: "Downhole pressure, shut in (bar)", range: "around", series }],
    key: [
      { name: "Stabilised", swatch: ring(`fill="${white}"`) },
      { name: "Still changing", swatch: ring(`fill="none" stroke="${white}" stroke-width="1.6"`) },
    ],
  };
}

export const periodName = (p: ShutInPeriod) =>
  `${p.well}, from ${shortDay(p.start)} (${p.end - p.start + 1} days)`;

export function buildUps(data: Volve, periods: ShutInPeriod[]): Spec {
  const seen: Record<string, number> = {};
  const series: Series[] = periods.map((period) => {
    const points = buildUp(data.pressure, period);
    seen[period.well] = (seen[period.well] ?? -1) + 1;
    return {
      name: periodName(period),
      unlisted: true,
      kind: "line",
      points: true,
      width: 1.9,
      dash: DASHES[seen[period.well] % DASHES.length],
      colour: data.colours.wells[period.well],
      x: points.map((p) => p.day),
      y: points.map((p) => p.dhp),
      title: (i) => `${period.well}, ${shortDay(points[i].date)}`,
      read: (i) =>
        `${fixed(points[i].dhp, 1)} bar, ${points[i].day ? `day ${points[i].day} shut in` : "last day flowing"}`,
    };
  });
  const last = Math.max(1, ...series.flatMap((s) => s.x));
  return {
    describe: "Downhole pressure by day after shutting in",
    height: { wide: 420, narrow: 340 },
    domain: [-last * 0.03, last * 1.03],
    xTitle: "Days shut in (day 0 is the last day flowing)",
    pointwise: true,
    panels: [{ title: "Downhole pressure (bar)", range: "around", series }],
  };
}

export function sameDay(data: Volve, { from, to }: View): Spec | null {
  const byDate = new Map<number, { well: string; dhp: number }[]>();
  for (const [well, { day, dhp }] of Object.entries(data.pressure.shut_in)) {
    day.forEach((d, i) => {
      if (d >= from && d <= to) byDate.set(d, [...(byDate.get(d) ?? []), { well, dhp: dhp[i] }]);
    });
  }
  const shared = [...byDate].filter(([, readings]) => readings.length > 1).sort(([a], [b]) => a - b);
  if (!shared.length) return null;
  const joins: Series = {
    name: "",
    unlisted: true,
    kind: "line",
    width: 1,
    colour: data.colours.reference,
    x: shared.flatMap(([d]) => [d + 0.5, d + 0.5, d + 0.5]),
    y: shared.flatMap(([, r]) => [Math.min(...r.map((v) => v.dhp)), Math.max(...r.map((v) => v.dhp)), null]),
  };
  const dots: Series[] = Object.entries(data.colours.wells).flatMap(([well, colour]) => {
    const own = shared.flatMap(([d, r]) =>
      r.filter((v) => v.well === well).map((v) => ({ day: d, dhp: v.dhp })),
    );
    if (!own.length) return [];
    return {
      name: well,
      kind: "dots",
      colour,
      x: own.map((p) => p.day + 0.5),
      y: own.map((p) => p.dhp),
      title: (i: number) => `${well}, ${longDay(own[i].day)}`,
      read: (i: number) => `${fixed(own[i].dhp, 1)} bar`,
    };
  });
  return {
    describe: "Shut-in pressure on days when two or more producers were shut in",
    height: { wide: 420, narrow: 340 },
    domain: [from, to + 1],
    period: byDay,
    pointwise: true,
    panels: [{ title: "Downhole pressure, shut in (bar)", range: "around", series: [joins, ...dots] }],
  };
}
