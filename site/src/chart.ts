import type { Values } from "./data";
import { shortDay } from "./dates";
import { axisLabels, linearTicks, timeTicks, type Tick } from "./scales";

export interface Series {
  name: string;
  colour: string;
  kind: "line" | "area" | "dots" | "bars";
  x: number[];
  y: Values;
  /** Lower edge of an area. Without it the area starts at zero. */
  base?: Values;
  /** Fills an area with exactly this colour and no edge, in place of the series colour at half strength. */
  fill?: string;
  width?: number;
  dash?: string;
  hatched?: boolean;
  /** Draws a dot at every point of a line. */
  points?: boolean;
  /** Dots drawn as rings, point by point. `ring` draws the key's dot as one. */
  open?: boolean[];
  ring?: boolean;
  /** Width of a bar in x units. */
  barWidth?: number;
  /** The value shown when a visitor points at the chart. */
  read?: (index: number) => string;
  /** Heading for a chart read point by point. */
  title?: (index: number) => string;
  /** Leaves the series out of the key. */
  unlisted?: boolean;
}

export interface Panel {
  title: string;
  share?: number;
  /** A fixed range, or how to fit one: from zero, around the data, or around it on a log scale. */
  range: [number, number] | "zero" | "around" | "log";
  ticks?: number[];
  series: Series[];
  reference?: number;
  rows?: Row[];
}

/** One horizontal strip of coloured runs. */
export interface Row {
  label: string;
  runs: { from: number; to: number; colour: string; faded: boolean; state: string }[];
}

/** A shaded stretch of the x axis. */
export interface Band {
  name: string;
  spans: [number, number][];
  fill: string;
  swatch: string;
  panel?: number;
}

/** A labelled marker above the first panel. */
export interface Mark {
  name: string;
  x: number;
  label: string;
  colour: string;
  symbol: "triangle" | "diamond" | "line";
  note: string;
}

export interface Spec {
  describe: string;
  height: { wide: number; narrow: number };
  domain: [number, number];
  /** Set on a time axis: the days covered by the point at x, and what to call them. */
  period?: { span: (x: number) => [number, number]; name: (x: number) => string };
  xTitle?: string;
  xTicks?: number[];
  panels: Panel[];
  bands?: Band[];
  marks?: Mark[];
  /** Entries added to the key for things that are not series. */
  key?: { name: string; swatch: string }[];
  /** Lets a visitor hide and show series from the key. */
  selectable?: boolean;
  /** Reads the point closest to the pointer, for charts where series don't share x values. */
  pointwise?: boolean;
}

interface Point {
  px: number;
  py: number;
  colour: string;
  title: string;
  value: string;
}

interface Reading {
  px: number;
  title: string;
  lines: { name: string; colour: string; value: string }[];
  notes: string[];
  dots: { px: number; py: number; colour: string }[];
}

interface Box {
  top: number;
  bottom: number;
  y: (value: number) => number;
}

const NARROW = 560;
const DIGIT = 7.7;
const LABEL_LETTER = 6.3;
const HEADROOM = 0.08;
const DRAG_START = 8;
/** Lines with this many points are drawn without dots. */
const CROWDED = 400;

let hatchings = 0;

const n = (value: number) => Math.round(value * 10) / 10;
const attribute = (text: string) => text.replace(/&/g, "&amp;").replace(/"/g, "&quot;").replace(/</g, "&lt;");

function finite(series: Series[]): number[] {
  return series.flatMap((s) => [...s.y, ...(s.base ?? [])]).filter((v): v is number => v !== null);
}

/** A little room around the values, or the ticks on either side of them where fewer than two would show. */
function logRange(low: number, high: number, ticks: number[]): [number, number] {
  const [bottom, top] = [low / 1.25, high * 1.25];
  if (ticks.filter((t) => t >= bottom && t <= top).length > 1) return [bottom, top];
  return [ticks.filter((t) => t <= bottom).pop() ?? bottom, ticks.find((t) => t >= top) ?? top];
}

function fit(panel: Panel, series: Series[]): [number, number] {
  if (Array.isArray(panel.range)) return panel.range;
  let values = finite(series);
  if (panel.range === "log") values = values.filter((v) => v > 0);
  if (!values.length) return panel.range === "log" ? [1, 10] : [0, 1];
  const low = values.reduce((a, b) => Math.min(a, b));
  const high = values.reduce((a, b) => Math.max(a, b));
  if (panel.range === "log") return logRange(low, high, panel.ticks ?? []);
  if (panel.range === "zero") return [Math.min(0, low), high > 0 ? high * (1 + HEADROOM) : 1];
  const pad = (high - low) * HEADROOM || Math.abs(high) * HEADROOM || 1;
  return [low - pad, high + pad];
}

export function swatch(series: Pick<Series, "kind" | "colour" | "fill" | "dash" | "ring">): string {
  const { colour } = series;
  const shape = {
    line: `<path d="M0 6H18" stroke="${colour}" stroke-width="2.5" stroke-dasharray="${series.dash ?? ""}"/>`,
    area: `<rect y="1" width="18" height="10" rx="2" fill="${series.fill ?? colour}" fill-opacity="${series.fill ? 1 : 0.6}"/>`,
    dots: series.ring
      ? `<circle cx="9" cy="6" r="3.6" fill="none" stroke="${colour}" stroke-width="1.6"/>`
      : `<circle cx="9" cy="6" r="4" fill="${colour}"/>`,
    bars: `<rect x="3" width="12" height="12" rx="2" fill="${colour}"/>`,
    triangle: `<path d="M4 2H14L9 11Z" fill="${colour}"/>`,
    diamond: `<path d="M9 0L15 6L9 12L3 6Z" fill="${colour}"/>`,
  }[series.kind as string];
  return `<svg class="swatch" viewBox="0 0 18 12" aria-hidden="true">${shape}</svg>`;
}

/** A chart that redraws itself to fit its column, with values read by mouse, touch or arrow keys. */
export class Chart {
  readonly element = document.createElement("figure");
  private readonly head = document.createElement("div");
  private readonly key = document.createElement("div");
  private readonly now = document.createElement("p");
  private readonly plot = document.createElement("div");
  private readonly tip = document.createElement("div");
  private readonly hatch = `hatch-${++hatchings}`;
  private readonly hidden = new Set<string>();
  private spec!: Spec;
  private onScreen = false;
  private stale = true;
  private toX = (px: number) => px;
  private left = 0;
  private right = 0;
  private readings: Reading[] = [];
  private points: Point[] = [];
  private rows: { box: Box; rows: Row[] } | null = null;
  private current = -1;

  /** `onZoom` receives the first and last day a visitor drags across, on time charts. */
  constructor(private readonly onZoom?: (from: number, to: number) => void) {
    this.element.className = "chart";
    this.head.className = "head";
    this.key.className = "key";
    this.now.className = "now";
    this.now.setAttribute("aria-live", "polite");
    this.plot.className = "plot";
    this.plot.tabIndex = 0;
    this.tip.className = "tip";
    this.tip.hidden = true;
    this.head.append(this.now, this.key);
    this.element.append(this.head, this.plot, this.tip);
    this.listen();
    onScreen.observe(this.element);
    watched.set(this.element, (visible) => {
      this.onScreen = visible;
      if (visible && this.stale) this.draw();
    });
    new ResizeObserver(() => this.redraw()).observe(this.plot);
  }

  set(spec: Spec): void {
    this.spec = spec;
    this.plot.setAttribute("role", "img");
    this.plot.setAttribute("aria-label", spec.describe);
    this.drawKey();
    this.redraw();
  }

  private redraw(): void {
    if (!this.spec) return;
    this.stale = true;
    this.plot.style.height = `${this.height}px`;
    if (this.onScreen) this.draw();
  }

  private get narrow(): boolean {
    return this.plot.clientWidth < NARROW;
  }

  private get height(): number {
    return this.narrow ? this.spec.height.narrow : this.spec.height.wide;
  }

  private shown(panel: Panel): Series[] {
    return panel.series.filter((s) => !this.hidden.has(s.name));
  }

  // ------------------------------------------------------------------ key

  private drawKey(): void {
    const { spec } = this;
    const listed = spec.panels.flatMap((p) => p.series).filter((s) => !s.unlisted);
    const seen = new Set<string>();
    const entries = listed
      .filter((s) => !seen.has(s.name) && seen.add(s.name))
      .sort((a, b) => Number(!a.read) - Number(!b.read));
    const values = entries.map((s) => {
      const label = `${swatch(s)}<span>${s.name}</span><b data-value="${attribute(s.name)}"></b>`;
      if (!spec.selectable) return `<span class="entry">${label}</span>`;
      const pressed = !this.hidden.has(s.name);
      return `<button class="entry" data-toggle="${attribute(s.name)}" aria-pressed="${pressed}">${label}</button>`;
    });
    const marks = (spec.marks ?? []).filter(
      (m) => m.symbol !== "line" && !seen.has(m.name) && seen.add(m.name),
    );
    const others = [
      ...marks.map((m) => ({ name: m.name, swatch: swatch({ kind: m.symbol as "dots", colour: m.colour }) })),
      ...(spec.bands ?? [])
        .filter((b) => b.spans.length)
        .map((b) => ({ name: b.name, swatch: swatch({ kind: "bars", colour: b.swatch }) })),
      ...(spec.key ?? []),
    ].map((e) => `<span class="entry other">${e.swatch}<span>${e.name}</span></span>`);
    this.key.innerHTML = [...values, ...others].join("");
    this.key.hidden = !values.length && !others.length;
  }

  // ------------------------------------------------------------------ drawing

  private draw(): void {
    const width = this.plot.clientWidth;
    if (!width) return;
    this.stale = false;
    this.clear();
    const { spec, height, narrow } = this;
    const panels = spec.panels.map((panel) => ({
      panel,
      series: this.shown(panel),
      range: fit(panel, this.shown(panel)),
    }));

    const ticks = panels.map(({ panel, range }): Tick[] => {
      if (panel.rows) {
        return panel.rows.map((row, r) => ({ value: r + 0.5, label: narrow ? "" : row.label }));
      }
      const share = (panel.share ?? 1) / spec.panels.reduce((sum, p) => sum + (p.share ?? 1), 0);
      const values = panel.ticks ?? linearTicks(range, Math.max(2, Math.round((height * share) / 52)));
      const inside = values.filter((v) => v >= range[0] && v <= range[1]);
      const labels = axisLabels(panel.range === "log" ? [...inside, 1] : inside);
      return inside.map((value, i) => ({ value, label: labels[i] }));
    });
    this.left = Math.max(0, ...ticks.flat().map((t) => t.label.length)) * DIGIT + 9;
    this.right = width - (narrow ? 4 : 12);
    if (panels[0].panel.rows && narrow) this.left = 0;

    const [from, to] = spec.domain;
    const scale = (this.right - this.left) / (to - from || 1);
    const x = (value: number) => this.left + (value - from) * scale;
    this.toX = (px) => from + (px - this.left) / scale;

    const lane = this.placeMarks(x);
    const foot = spec.xTitle ? 42 : 22;
    const titles = panels.map(({ panel }): number => (panel.title ? 24 : 0));
    const gap = 18;
    const room = height - foot - lane.height - titles.reduce((a, b) => a + b) - gap * (panels.length - 1);
    const shares = panels.reduce((sum, { panel }) => sum + (panel.share ?? 1), 0);

    const parts: string[] = [];
    const boxes: Box[] = [];
    let top = 0;
    panels.forEach(({ panel, range }, i) => {
      const start = top + titles[i] + (i === 0 ? lane.height : 0);
      const bottom = start + (room * (panel.share ?? 1)) / shares;
      const log = panel.range === "log";
      const position = log
        ? (v: number) => Math.log(v / range[0]) / Math.log(range[1] / range[0])
        : (v: number) => (v - range[0]) / (range[1] - range[0]);
      const y = panel.rows
        ? (v: number) => start + (v / panel.rows!.length) * (bottom - start)
        : (v: number) => bottom - position(v) * (bottom - start);
      boxes.push({ top: start, bottom, y });
      if (panel.title) parts.push(`<text class="title" x="0" y="${n(top + 12)}">${panel.title}</text>`);
      top = bottom + gap;
    });

    const xTicks = this.xTicks(width);
    panels.forEach(({ panel, series }, i) => {
      const box = boxes[i];
      parts.push(this.bands(i, box, x));
      if (!panel.rows) {
        for (const tick of ticks[i]) {
          parts.push(`<path class="grid" d="M${n(this.left)} ${n(box.y(tick.value))}H${n(this.right)}"/>`);
        }
      }
      for (const tick of ticks[i]) {
        parts.push(
          `<text class="tick" x="${n(this.left - 8)}" y="${n(box.y(tick.value) + 3.5)}" text-anchor="end">${tick.label}</text>`,
        );
      }
      if (panel.reference !== undefined) {
        parts.push(
          `<path class="reference" d="M${n(this.left)} ${n(box.y(panel.reference))}H${n(this.right)}"/>`,
        );
      }
      if (panel.rows) parts.push(this.strips(panel.rows, box, x));
      parts.push(...series.map((s) => this.series(s, box, x)));
    });

    const bottom = boxes[boxes.length - 1].bottom;
    let taken = -Infinity;
    for (const tick of xTicks) {
      parts.push(`<path class="notch" d="M${n(x(tick.value))} ${n(bottom)}v4"/>`);
      const half = (tick.label.length * DIGIT) / 2;
      const centre = this.inside(x(tick.value), half);
      if (centre - half < taken) continue;
      taken = centre + half + 6;
      parts.push(
        `<text class="tick" x="${n(centre)}" y="${n(bottom + 17)}" text-anchor="middle">${tick.label}</text>`,
      );
    }
    if (spec.xTitle) {
      parts.push(
        `<text class="title" x="${n((this.left + this.right) / 2)}" y="${n(height - 4)}" text-anchor="middle">${spec.xTitle}</text>`,
      );
    }
    parts.push(lane.draw(titles[0], boxes[0].bottom));

    this.plot.innerHTML =
      `<svg width="${width}" height="${height}" viewBox="0 0 ${width} ${height}" aria-hidden="true">` +
      `<defs><pattern id="${this.hatch}" width="6" height="6" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">` +
      `<path d="M0 0V6" stroke="rgba(231,76,60,.9)" stroke-width="2.4"/></pattern></defs>` +
      `${parts.join("")}<g class="pointer"></g></svg>`;
    this.prepareReadings(panels, boxes, x);
  }

  /** Keeps a centred label clear of the plot's edges. */
  private inside(px: number, half: number): number {
    return Math.min(Math.max(px, half), this.right + 4 - half);
  }

  private xTicks(width: number): Tick[] {
    const { spec } = this;
    if (spec.period) return timeTicks(spec.domain, this.right - this.left);
    const values = (spec.xTicks ?? linearTicks(spec.domain, width / 90)).filter(
      (v) => v >= spec.domain[0] && v <= spec.domain[1],
    );
    const labels = spec.xTicks ? values.map(String) : axisLabels(values);
    return values.map((value, i) => ({ value, label: labels[i] }));
  }

  private bands(panel: number, box: Box, x: (v: number) => number): string {
    const [from, to] = this.spec.domain;
    return (this.spec.bands ?? [])
      .filter((band) => band.panel === undefined || band.panel === panel)
      .flatMap((band) =>
        band.spans.map(([a, b]) => {
          const start = x(Math.max(a, from));
          const width = Math.max(1, x(Math.min(b, to)) - start);
          return `<rect x="${n(start)}" y="${n(box.top)}" width="${n(width)}" height="${n(box.bottom - box.top)}" fill="${band.fill}"/>`;
        }),
      )
      .join("");
  }

  private strips(rows: Row[], box: Box, x: (v: number) => number): string {
    return rows
      .map((row, r) => {
        const top = box.y(r) + (this.narrow ? 24 : 2);
        const height = box.y(r + 1) - top - 2;
        const label = this.narrow ? `<text class="tick" x="0" y="${n(top - 6)}">${row.label}</text>` : "";
        const runs = row.runs.map(
          (run) =>
            `<rect x="${n(x(run.from))}" y="${n(top)}" width="${n(Math.max(0.5, x(run.to) - x(run.from)))}" height="${n(height)}" fill="${run.colour}"${run.faded ? ' fill-opacity=".6"' : ""}/>`,
        );
        return label + runs.join("");
      })
      .join("");
  }

  private series(s: Series, box: Box, x: (v: number) => number): string {
    const { y } = box;
    if (s.kind === "bars") {
      const half = (s.barWidth ?? 1) / 2;
      const radius = (x(half) - x(0)) * 2 > 12 ? 4 : 0;
      const bars = s.x.map((at, i) => {
        const value = s.y[i];
        if (!value) return "";
        const [a, b, top] = [x(at - half), x(at + half), y(value)];
        return `M${n(a)} ${n(box.bottom)}V${n(top + radius)}q0 ${-radius} ${radius} ${-radius}H${n(b - radius)}q${radius} 0 ${radius} ${radius}V${n(box.bottom)}Z`;
      });
      return `<path fill="${s.colour}" d="${bars.join("")}"/>`;
    }
    if (s.kind === "dots") {
      return s.x
        .map((at, i) =>
          s.y[i] === null
            ? ""
            : `<circle cx="${n(x(at))}" cy="${n(y(s.y[i]!))}" r="3" ${
                s.open?.[i] ? `fill="none" stroke="${s.colour}" stroke-width="1.2"` : `fill="${s.colour}"`
              }/>`,
        )
        .join("");
    }
    if (s.kind === "area") return this.area(s, x, y);
    const dots =
      s.points && s.x.length < CROWDED
        ? s.x.map((at, i) => (s.y[i] === null ? "" : `M${n(x(at))} ${n(y(s.y[i]!))}h0`)).join("")
        : "";
    return (
      `<path class="line" stroke="${s.colour}" stroke-width="${s.width ?? 1.6}" stroke-dasharray="${s.dash ?? ""}" d="${line(s.x, s.y, x, y)}"/>` +
      (dots && `<path class="line" stroke="${s.colour}" stroke-width="5" d="${dots}"/>`)
    );
  }

  private area(s: Series, x: (v: number) => number, y: (v: number) => number): string {
    const fill = s.hatched
      ? `fill="url(#${this.hatch})"`
      : `fill="${s.fill ?? s.colour}"${s.fill ? "" : ' fill-opacity=".5"'}`;
    const edge =
      s.fill || s.hatched
        ? ""
        : `<path class="line" stroke="${s.colour}" stroke-width="1" d="${line(s.x, s.y, x, y)}"/>`;
    const areas = runs(s.y)
      .map(([a, b]) => {
        const index = Array.from({ length: b - a + 1 }, (_, i) => a + i);
        const upper = index.map((i) => `${n(x(s.x[i]))} ${n(y(s.y[i]!))}`);
        const lower = index.reverse().map((i) => `${n(x(s.x[i]))} ${n(y(s.base?.[i] ?? 0))}`);
        return `<path ${fill} d="M${upper.join("L")}L${lower.join("L")}Z"/>`;
      })
      .join("");
    return areas + edge;
  }

  /** Puts the marks' labels on as many lines as they need to stay clear of each other. */
  private placeMarks(x: (v: number) => number) {
    const marks = [...(this.spec.marks ?? [])].sort((a, b) => a.x - b.x);
    const ends: number[] = [];
    const placed = marks.map((mark) => {
      const half = (mark.label.length * LABEL_LETTER) / 2;
      const centre = Math.min(Math.max(x(mark.x), this.left + half), this.right - half);
      let line = ends.findIndex((end) => end < centre - half);
      if (line < 0) line = ends.push(0) - 1;
      ends[line] = centre + half + 8;
      return { mark, centre, line };
    });
    const lines = ends.length;
    const height = lines ? lines * 15 + 12 : 0;
    const draw = (top: number, bottom: number) => {
      const baseline = (line: number) => top + (lines - line) * 15 - 4;
      const tip = top + height;
      const symbols = placed.map(({ mark, line }) => {
        const px = x(mark.x);
        const stem = `M${n(px)} ${n(baseline(line) + 4)}V`;
        if (mark.symbol === "line") return `<path class="reference" d="${stem}${n(bottom)}"/>`;
        const shape =
          mark.symbol === "triangle"
            ? `M${n(px - 5)} ${n(tip - 10)}h10l-5 8Z`
            : `M${n(px)} ${n(tip - 11)}l5 5l-5 5l-5 -5Z`;
        const lead = line ? `<path stroke="${mark.colour}" opacity=".45" d="${stem}${n(tip - 10)}"/>` : "";
        return `${lead}<path fill="${mark.colour}" d="${shape}"/>`;
      });
      // Drawn last, so that a label covers the stems that pass behind it.
      const labels = placed.map(
        ({ mark, centre, line }) =>
          `<text class="mark" x="${n(centre)}" y="${n(baseline(line))}" text-anchor="middle">${mark.label}</text>`,
      );
      return [...symbols, ...labels].join("");
    };
    return { height, draw };
  }

  // ------------------------------------------------------------------ reading values

  private prepareReadings(
    panels: { panel: Panel; series: Series[] }[],
    boxes: Box[],
    x: (v: number) => number,
  ): void {
    this.points = [];
    this.readings = [];
    this.rows = panels[0].panel.rows ? { box: boxes[0], rows: panels[0].panel.rows } : null;
    const readable = panels.flatMap(({ series }, i) =>
      series.filter((s) => s.read).map((s) => ({ s, box: boxes[i] })),
    );

    if (this.spec.pointwise) {
      this.points = readable
        .flatMap(({ s, box }) =>
          s.x.flatMap((at, i) =>
            s.y[i] === null
              ? []
              : {
                  px: x(at),
                  py: box.y(s.y[i]!),
                  colour: s.colour,
                  title: s.title?.(i) ?? s.name,
                  value: s.read!(i),
                },
          ),
        )
        .sort((a, b) => a.px - b.px);
      return;
    }

    const { period } = this.spec;
    const at = new Map<number, Reading>();
    for (const { s, box } of readable) {
      s.x.forEach((value, i) => {
        if (s.y[i] === null) return;
        let reading = at.get(value);
        if (!reading) {
          const title = period?.name(value) ?? s.title?.(i) ?? String(value);
          reading = { px: x(value), title, lines: [], notes: this.notes(value), dots: [] };
          at.set(value, reading);
        }
        reading.lines.push({ name: s.name, colour: s.colour, value: s.read!(i) });
        if (s.kind === "line" || s.kind === "area") {
          reading.dots.push({ px: x(value), py: box.y(s.y[i]!), colour: s.colour });
        }
      });
    }
    this.readings = [...at.values()].sort((a, b) => a.px - b.px);
  }

  private notes(value: number): string[] {
    const { period, marks = [], bands = [] } = this.spec;
    if (!period) return [];
    const [from, to] = period.span(value);
    return [
      ...marks.filter((m) => m.x >= from && m.x < to).map((m) => m.note),
      ...bands.filter((b) => b.spans.some(([a, end]) => a < to && end > from)).map((b) => b.name),
    ];
  }

  private listen(): void {
    let start: { px: number; py: number; touch: boolean } | null = null;
    let zooming = false;
    const place = (event: PointerEvent) => {
      const box = this.plot.getBoundingClientRect();
      return {
        px: event.clientX - box.left,
        py: event.clientY - box.top,
        touch: event.pointerType !== "mouse",
      };
    };

    this.plot.addEventListener("pointerdown", (event) => {
      start = place(event);
    });
    this.plot.addEventListener("pointermove", (event) => {
      const now = place(event);
      const canZoom = this.onZoom && this.spec.period;
      if (start && !start.touch && canZoom && (zooming || Math.abs(now.px - start.px) > DRAG_START)) {
        if (!zooming) this.plot.setPointerCapture(event.pointerId);
        zooming = true;
        this.select(start.px, now.px);
        return;
      }
      if (!now.touch || start) this.point(now.px, now.py, now.touch);
    });
    this.plot.addEventListener("pointerup", (event) => {
      const now = place(event);
      if (zooming && start) {
        this.clear();
        this.onZoom!(...this.daysBetween(start.px, now.px));
      } else if (now.touch) {
        this.point(now.px, now.py, true);
      }
      start = null;
      zooming = false;
    });
    this.plot.addEventListener("pointercancel", () => {
      start = null;
      zooming = false;
      this.clear();
    });
    this.plot.addEventListener("pointerleave", (event) => {
      if (event.pointerType === "mouse" && !zooming) this.clear();
    });
    this.plot.addEventListener("blur", () => this.clear());
    this.plot.addEventListener("keydown", (event) => {
      if (event.key === "Escape") this.clear();
      const step = { ArrowLeft: -1, ArrowRight: 1 }[event.key];
      const count = this.points.length || this.readings.length;
      if (!step || !count) return;
      event.preventDefault();
      const next = this.current < 0 ? (step > 0 ? 0 : count - 1) : this.current + step;
      this.show(Math.min(count - 1, Math.max(0, next)), false);
    });
    this.key.addEventListener("click", (event) => {
      const name = (event.target as HTMLElement).closest<HTMLElement>("[data-toggle]")?.dataset.toggle;
      if (!name) return;
      if (!this.hidden.delete(name)) this.hidden.add(name);
      this.drawKey();
      this.redraw();
    });
  }

  private clampX(px: number): number {
    return Math.min(Math.max(px, this.left), this.right);
  }

  private daysBetween(a: number, b: number): [number, number] {
    const [from, to] = [a, b].map((px) => this.toX(this.clampX(px))).sort((p, q) => p - q);
    return [Math.floor(from), Math.max(Math.floor(from), Math.ceil(to) - 1)];
  }

  private select(a: number, b: number): void {
    const [from, to] = [this.clampX(a), this.clampX(b)].sort((p, q) => p - q);
    this.overlay(
      `<rect class="selection" x="${n(from)}" width="${n(to - from)}" height="${this.height - 22}"/>`,
    );
    const title = this.daysBetween(a, b).map(shortDay).join(" to ");
    this.tell({ px: this.clampX(b), title, lines: [], notes: [], dots: [] }, false);
  }

  private overlay(svg: string): void {
    const layer = this.plot.querySelector(".pointer");
    if (layer) layer.innerHTML = svg;
  }

  private point(px: number, py: number, touch: boolean): void {
    if (this.rows) return this.pointAtRow(px, py, touch);
    const targets = this.points.length ? this.points : this.readings;
    if (!targets.length) return;
    let best = 0;
    let shortest = Infinity;
    targets.forEach((target, i) => {
      const distance = "py" in target ? Math.hypot(target.px - px, target.py - py) : Math.abs(target.px - px);
      if (distance < shortest) [best, shortest] = [i, distance];
    });
    this.show(best, touch);
  }

  private pointAtRow(px: number, py: number, touch: boolean): void {
    const { box, rows } = this.rows!;
    const r = Math.min(
      rows.length - 1,
      Math.max(0, Math.floor(((py - box.top) / (box.bottom - box.top)) * rows.length)),
    );
    const at = this.toX(this.clampX(px));
    const run = rows[r].runs.find((run) => at >= run.from && at < run.to);
    const title = `${rows[r].label}, ${this.spec.period!.name(at)}`;
    this.overlay(`<path class="cross" d="M${n(this.clampX(px))} ${n(box.y(r))}V${n(box.y(r + 1))}"/>`);
    this.tell(
      { title, lines: [], notes: [run?.state ?? "outside the well's life"], px: this.clampX(px), dots: [] },
      touch,
    );
  }

  private show(index: number, touch: boolean): void {
    this.current = index;
    if (this.points.length) {
      const p = this.points[index];
      this.overlay(`<circle class="ring" cx="${n(p.px)}" cy="${n(p.py)}" r="7" stroke="${p.colour}"/>`);
      this.tell({ px: p.px, title: p.title, lines: [], notes: [p.value], dots: [] }, touch);
      return;
    }
    const reading = this.readings[index];
    const dots = reading.dots.map(
      (d) => `<circle class="dot" cx="${n(d.px)}" cy="${n(d.py)}" r="4" fill="${d.colour}"/>`,
    );
    this.overlay(
      `<path class="cross" d="M${n(reading.px)} 24V${this.height - (this.spec.xTitle ? 42 : 22)}"/>${dots.join("")}`,
    );
    this.tell(reading, touch);
  }

  /** A mouse gets a box beside the pointer. A finger would cover it, so touch fills in the key instead. */
  private tell(reading: Reading, touch: boolean): void {
    if (touch) {
      this.element.classList.add("reading");
      this.now.innerHTML = `<b>${reading.title}</b> ${reading.notes.join(". ")}`;
      const values = new Map(reading.lines.map((l) => [l.name, l.value]));
      this.key.querySelectorAll<HTMLElement>("[data-value]").forEach((cell) => {
        cell.innerHTML = withUnit(values.get(cell.dataset.value!) ?? "");
      });
      return;
    }
    const lines = reading.lines.map(
      (l) =>
        `<li><i style="background:${l.colour}"></i><span>${l.name}</span><b>${withUnit(l.value)}</b></li>`,
    );
    this.tip.innerHTML =
      `<strong>${reading.title}</strong>` +
      (lines.length ? `<ul>${lines.join("")}</ul>` : "") +
      reading.notes.map((note) => `<p>${note}</p>`).join("");
    this.tip.hidden = false;
    const onRight = reading.px < (this.left + this.right) / 2;
    const width = this.tip.offsetWidth;
    this.tip.style.left = `${n(onRight ? reading.px + 14 : reading.px - width - 14)}px`;
    this.tip.style.top = `${this.plot.offsetTop + 34}px`;
  }

  clear(): void {
    this.current = -1;
    this.tip.hidden = true;
    this.overlay("");
    if (!this.element.classList.contains("reading")) return;
    this.element.classList.remove("reading");
    this.now.textContent = "";
    this.key.querySelectorAll("[data-value]").forEach((cell) => (cell.textContent = ""));
  }
}

const withUnit = (value: string) => value.replace(/ .+/, "<small>$&</small>");

/** First and last index of each unbroken run of values. */
function runs(values: Values): [number, number][] {
  const found: [number, number][] = [];
  values.forEach((value, i) => {
    if (value === null) return;
    if (i > 0 && values[i - 1] !== null) found[found.length - 1][1] = i;
    else found.push([i, i]);
  });
  return found;
}

function line(xs: number[], ys: Values, x: (v: number) => number, y: (v: number) => number): string {
  return runs(ys)
    .map(([a, b]) => {
      const points = [];
      for (let i = a; i <= b; i++) points.push(`${n(x(xs[i]))} ${n(y(ys[i]!))}`);
      return `M${points.join("L")}${a === b ? "h0" : ""}`;
    })
    .join("");
}

const watched = new WeakMap<Element, (visible: boolean) => void>();
const onScreen = new IntersectionObserver(
  (entries) => entries.forEach((e) => watched.get(e.target)?.(e.isIntersecting)),
  { rootMargin: "300px 0px" },
);
