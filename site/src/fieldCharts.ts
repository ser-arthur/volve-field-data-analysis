import type { Series, Spec } from "./chart";
import type { Span, Values, Volve } from "./data";
import { longDay, longMonth, monthMiddle, monthOf, monthStart, yearOf } from "./dates";
import { fixed } from "./scales";
import { slice, type Slice, type View } from "./slice";

/** Daily voidage replacement ratios go as high as 23.6. The axis stops here and marks the days above it. */
const DAILY_VRR_TOP = 4;
export const PERCENT_TICKS = [0, 20, 40, 60, 80, 100];
export const PERCENT_RANGE: [number, number] = [0, 105];
const LOG_TICKS = [50, 100, 200, 500, 1000, 2000, 5000, 10000];

/** Stops are stored with their last day, and a band ends where the next day starts. */
export const bandOf = (spans: Span[], [from, to]: [number, number]): Span[] =>
  spans.map(([a, b]): Span => [a, b + 1]).filter(([a, b]) => b > from && a < to);

export const reader =
  (values: Values, unit: string, decimals = 0) =>
  (i: number) =>
    `${fixed(values[i]!, decimals)}${unit}`;

const added = (a: Values, b: Values): Values =>
  a.map((v, i) => (v === null || b[i] === null ? null : v + b[i]!));

/** Oil and water stacked, over gas. Field and well pages share it. */
export function producedPanels(data: Volve, s: Slice): Spec["panels"] {
  const { oil, water, gas } = data.colours;
  const [oilRate, waterRate, gasRate] = ["oil", "water", "gas"].map(s.column);
  return [
    {
      title: "Oil and water (Sm³/d)",
      share: 0.68,
      range: "zero",
      series: [
        { name: "Oil", kind: "area", colour: oil, x: s.x, y: oilRate, read: reader(oilRate, " Sm³/d") },
        {
          name: "Water",
          kind: "area",
          colour: water,
          x: s.x,
          y: added(oilRate, waterRate),
          base: oilRate,
          read: reader(waterRate, " Sm³/d"),
        },
      ],
    },
    {
      title: "Gas (Sm³/d)",
      share: 0.32,
      range: "zero",
      series: [
        { name: "Gas", kind: "line", colour: gas, x: s.x, y: gasRate, read: reader(gasRate, " Sm³/d") },
      ],
    },
  ];
}

export function phasePanels(data: Volve, s: Slice): Spec["panels"] {
  const cut = s.column("water_cut");
  const gor = s.column("gor");
  return [
    {
      title: "Water cut (%)",
      range: PERCENT_RANGE,
      ticks: PERCENT_TICKS,
      series: [
        {
          name: "Water cut",
          kind: "line",
          colour: data.colours.water,
          x: s.x,
          y: cut,
          read: reader(cut, "%", 1),
        },
      ],
    },
    {
      title: "Gas-oil ratio (Sm³/Sm³)",
      range: "around",
      series: [
        {
          name: "Gas-oil ratio",
          kind: "line",
          colour: data.colours.gas,
          x: s.x,
          y: gor,
          read: reader(gor, "", 1),
        },
      ],
    },
  ];
}

export const sharedGorBand = (data: Volve, s: Slice) => ({
  name: "Same GOR on all producers",
  spans: bandOf(
    data.field.shared_gor.map(([a, b]): Span => [monthStart(a), monthStart(b + 1) - 1]),
    s.domain,
  ),
  fill: data.colours.regime_fill,
  swatch: data.colours.vrr,
  panel: 1,
});

export const arrivalMark = (data: Volve, well: string, month: number) => ({
  name: "Water cut reached 5%",
  x: monthMiddle(month),
  label: well,
  colour: data.colours.marker,
  symbol: "triangle" as const,
  note: `Water cut on ${well} reached 5%`,
});

const fieldStops = (data: Volve, s: Slice) => ({
  name: "Field stopped 5+ days",
  spans: bandOf(data.field.stops, s.domain),
  fill: data.colours.stop_fill,
  swatch: "rgb(100 110 125)",
});

const isInside = (month: number, { from, to }: View) => monthStart(month) >= from && monthStart(month) <= to;

export function production(data: Volve, view: View): Spec {
  const s = slice(data.field, view);
  const { arrivals, half_water: half } = data.field;
  return {
    describe: "Oil, water and gas produced by the field over time",
    height: { wide: 540, narrow: 430 },
    domain: s.domain,
    period: s.period,
    panels: producedPanels(data, s),
    marks: [
      ...Object.entries(arrivals)
        .filter(([, month]) => isInside(month, view))
        .map(([well, month]) => arrivalMark(data, well, month)),
      ...(isInside(half, view)
        ? [
            {
              name: "",
              x: monthMiddle(half),
              label: "Field water cut 50%",
              colour: data.colours.reference,
              symbol: "line" as const,
              note: "Field water cut reached 50%",
            },
          ]
        : []),
    ],
    bands: [fieldStops(data, s)],
  };
}

export function voidage(data: Volve, view: View): Spec {
  const s = slice(data.field, view);
  const c = data.colours;
  const injected = s.column("wi");
  const withdrawn = added(s.column("oil"), s.column("water"));
  const either = (pick: (...values: number[]) => number): Values =>
    injected.map((v, i) => (v === null || withdrawn[i] === null ? null : pick(v, withdrawn[i]!)));
  const vrr = s.column("vrr");
  const cumulative = s.column("cum_vrr");
  const above = vrr.flatMap((v, i) => (view.daily && v !== null && v > DAILY_VRR_TOP ? [i] : []));
  const shading = { kind: "area" as const, x: s.x };
  const ratios: Series[] = [
    {
      name: view.daily ? "Daily ratio" : "Monthly ratio",
      kind: "line",
      colour: c.vrr,
      x: s.x,
      y: vrr.map((v) => (v !== null && view.daily ? Math.min(v, DAILY_VRR_TOP) : v)),
      read: reader(vrr, "", 2),
    },
    {
      name: "Ratio to date",
      kind: "line",
      colour: c.cum_vrr,
      width: 2.2,
      x: s.x,
      y: cumulative,
      read: reader(cumulative, "", 2),
    },
  ];
  if (above.length) {
    ratios.push({
      name: `Above ${DAILY_VRR_TOP}, off the scale`,
      kind: "dots",
      colour: c.vrr,
      x: above.map((i) => s.x[i]),
      y: above.map(() => DAILY_VRR_TOP),
    });
  }
  return {
    describe: "Water injected compared with oil and water withdrawn, and the ratio between them",
    height: { wide: 540, narrow: 430 },
    domain: s.domain,
    period: s.period,
    panels: [
      {
        title: "Volume in and out (Sm³/d)",
        share: 0.62,
        range: "zero",
        series: [
          {
            ...shading,
            name: "More in than out",
            colour: c.oil,
            fill: c.surplus_fill,
            y: either(Math.max),
            base: withdrawn,
          },
          {
            ...shading,
            name: "More out than in",
            colour: c.gas,
            fill: c.deficit_fill,
            hatched: true,
            y: withdrawn,
            base: either(Math.min),
          },
          {
            name: "Water injected",
            kind: "line",
            colour: c.injection,
            width: 1.9,
            x: s.x,
            y: injected,
            read: reader(injected, " Sm³/d"),
          },
          {
            name: "Liquid withdrawn",
            kind: "line",
            colour: c.withdrawal,
            dash: "2 3",
            x: s.x,
            y: withdrawn,
            read: reader(withdrawn, " Sm³/d"),
          },
        ],
      },
      {
        title: "Voidage replacement ratio",
        share: 0.38,
        range: view.daily ? [0, DAILY_VRR_TOP * 1.08] : "zero",
        reference: 1,
        series: ratios,
      },
    ],
    bands: [fieldStops(data, s)],
  };
}

export function phase(data: Volve, view: View): Spec {
  const s = slice(data.field, view);
  return {
    describe: "The field's water cut and gas-oil ratio over time",
    height: { wide: 500, narrow: 420 },
    domain: s.domain,
    period: s.period,
    panels: phasePanels(data, s),
    bands: [sharedGorBand(data, s), fieldStops(data, s)],
  };
}

function running(values: Values): number[] {
  let sum = 0;
  return values.map((v) => (sum += v ?? 0) / 1e6);
}

export function injectedAgainstOil(data: Volve, view: View): Spec {
  const daily = data.field.daily;
  const cut = (values: number[]) => values.slice(view.from - daily.first, view.to - daily.first + 1);
  const oil = cut(running(daily.oil as Values));
  const injected = cut(running(daily.wi as Values));
  const pad = (injected[injected.length - 1] - injected[0]) * 0.02 || 0.1;
  return {
    describe: "The field's cumulative oil against its cumulative water injected",
    height: { wide: 380, narrow: 300 },
    domain: [Math.max(0, injected[0] - pad), injected[injected.length - 1] + pad],
    xTitle: "Water injected so far (million Sm³)",
    pointwise: true,
    panels: [
      {
        title: "Oil produced so far (million Sm³)",
        range: "around",
        series: [
          {
            name: "Field",
            unlisted: true,
            kind: "line",
            colour: data.colours.oil,
            width: 2.4,
            x: injected,
            y: oil,
            title: (i) => longDay(view.from + i),
            read: (i) =>
              `${fixed(oil[i], 2)} million Sm³ of oil, ${fixed(injected[i], 2)} million Sm³ of water injected`,
          },
        ],
      },
    ],
  };
}

export function efficiencyByYear(data: Volve, view: View): Spec {
  const [first, last] = [yearOf(view.from), yearOf(view.to)];
  const years = Object.keys(data.field.efficiency)
    .map(Number)
    .filter((year) => year >= first && year <= last);
  const values = years.map((year) => data.field.efficiency[year]);
  return {
    describe: "Oil produced for each Sm³ of water injected, by year",
    height: { wide: 380, narrow: 280 },
    domain: [first - 0.6, last + 0.6],
    xTicks: years,
    panels: [
      {
        title: "Oil per Sm³ of water injected (Sm³)",
        range: "zero",
        series: [
          {
            name: "Oil per Sm³ injected",
            unlisted: true,
            kind: "bars",
            colour: data.colours.oil,
            barWidth: 0.65,
            x: years,
            y: values,
            title: (i) => String(years[i]),
            read: (i) => `${fixed(values[i], 2)} Sm³`,
          },
        ],
      },
    ],
  };
}

export function rateAgainstCumulative(data: Volve, view: View): Spec {
  const series: Series[] = Object.entries(data.colours.wells).flatMap(([well, colour]) => {
    const curve = data.field.rate_against_cumulative[well];
    if (!curve) return [];
    const shown = curve.month.flatMap((m, i) =>
      m >= monthOf(view.from) && m <= monthOf(view.to) ? [i] : [],
    );
    if (!shown.length) return [];
    return {
      name: well,
      kind: "line" as const,
      points: true,
      colour,
      x: shown.map((i) => curve.cum_oil[i]),
      y: shown.map((i) => curve.rate[i]),
      title: (i: number) => `${well}, ${longMonth(curve.month[shown[i]])}`,
      read: (i: number) =>
        `${fixed(curve.rate[shown[i]])} Sm³/d after ${fixed(curve.cum_oil[shown[i]], 2)} million Sm³`,
    };
  });
  const reach = Math.max(0.1, ...series.flatMap((s) => s.x));
  return {
    describe: "Each producer's oil rate against the oil it has produced so far",
    height: { wide: 440, narrow: 360 },
    domain: [-reach * 0.02, reach * 1.03],
    xTitle: "Oil the well has produced so far (million Sm³)",
    pointwise: true,
    selectable: true,
    panels: [{ title: "Oil rate while flowing (Sm³/d, log scale)", range: "log", ticks: LOG_TICKS, series }],
  };
}

export { LOG_TICKS };
