import { Chart, type Spec } from "./chart";
import type { Life, Volve } from "./data";
import { longDay, longMonth, shortDay, shortMonth, monthOf } from "./dates";
import * as field from "./fieldCharts";
import * as well from "./wellCharts";
import { buildUpSpeed, headline, lifeInside, sameDayPairs, summary, type Summary } from "./measures";
import { fixed } from "./scales";
import type { View } from "./slice";
import { buildUpSentence, list, markdown, wellNames } from "./words";

export type Page = "field" | "wells" | "compare" | "pressure";

export interface Context {
  data: Volve;
  view: View;
  life: Life;
  chooseLife: (life: Life) => void;
  zoom: (from: number, to: number) => void;
}

/** A piece of a page: an element, and how to bring it up to date when the dates or resolution change. */
interface Part {
  element: HTMLElement;
  update: () => void;
}

// ------------------------------------------------------------------ building blocks

/** `html` returns null to hide the block. */
function block(tag: string, className: string, html: () => string | null): Part {
  const element = document.createElement(tag);
  element.className = className;
  let last: string | null = "";
  return {
    element,
    update: () => {
      const next = html();
      if (next === last) return;
      last = next;
      element.hidden = next === null;
      element.innerHTML = next ?? "";
    },
  };
}

const heading = (text: string): Part => block("h2", "", () => text);
const caption = (text: () => string | null): Part => block("p", "caption", () => maybe(text(), markdown));
const note = (text: () => string | null): Part => block("p", "note", () => maybe(text(), markdown));

const maybe = (text: string | null, format: (text: string) => string) =>
  text === null ? null : format(text);

function paragraphs(label: () => string, texts: (() => string | null)[]): Part {
  return block("div", "shows", () => {
    const found = texts.map((text) => text()).filter((text): text is string => text !== null);
    if (!found.length) return null;
    return found.map((text, i) => `<p>${markdown(i ? text : `${label()} ${text}`)}</p>`).join("");
  });
}

/** What a chart shows. The text is about the whole record, and says so when the chart covers less. */
function shows(context: Context, ...texts: (() => string | null)[]): Part {
  const { start, end, text } = context.data;
  const whole = () => context.view.from === start && context.view.to === end;
  return paragraphs(() => (whole() ? text.shows : text.shows_whole), texts);
}

/** A chart, hidden when there is nothing to draw. */
function chart(context: Context, spec: () => Spec | null): Part {
  const drawn = new Chart(context.zoom);
  return {
    element: drawn.element,
    update: () => {
      const next = spec();
      drawn.element.hidden = next === null;
      drawn.clear();
      if (next) drawn.set(next);
    },
  };
}

function group(tag: string, className: string, parts: Part[]): Part {
  const element = document.createElement(tag);
  element.className = className;
  element.append(...parts.map((p) => p.element));
  return { element, update: () => parts.forEach((p) => p.update()) };
}

const section = (...parts: Part[]) => group("section", "", parts);
const halves = (...parts: Part[]) => group("div", "halves", parts);
const stack = (...parts: Part[]) => group("div", "", parts);

interface Card {
  label: string;
  value: string;
  unit?: string;
  help: string;
}

const card = ({ label, value, unit = "", help }: Card) => `
  <div class="card">
    <dt>${label}<button class="help" type="button" aria-expanded="false" aria-label="What is ${label.toLowerCase()}?">?</button></dt>
    <dd>${value}<small>${unit}</small></dd>
    <p class="meaning" role="tooltip">${help}</p>
  </div>`;

function table(head: string[], rows: string[][]): string {
  const cells = (tag: string, row: string[]) => row.map((c) => `<${tag}>${c}</${tag}>`).join("");
  return `<table><thead><tr>${cells("th", head)}</tr></thead><tbody>${rows.map((r) => `<tr>${cells("td", r)}</tr>`).join("")}</tbody></table>`;
}

const byResolution = (context: Context, text: { monthly: string; daily: string }) =>
  context.view.daily ? text.daily : text.monthly;

// ------------------------------------------------------------------ field overview

function fieldPage(context: Context): Part[] {
  const { data } = context;
  const { text } = data;
  const by = (name: string) => () => byResolution(context, text[name]);
  const draw = (spec: (data: Volve, view: View) => Spec) => chart(context, () => spec(data, context.view));

  const cards = block("div", "summary", () => {
    const h = headline(data, context.view.from, context.view.to);
    const period = h.month === null ? `${shortDay(h.from)} to ${shortDay(h.to)}` : longMonth(h.month);
    const help = text.field_cards;
    return `
      <div class="group"><h3>${period}</h3><dl>
        ${card({ label: "Oil rate", value: fixed(h.oilRate), unit: "Sm³/d", help: help.oil_rate })}
        ${card({ label: "Water cut", value: fixed(h.waterCut, 1), unit: "%", help: help.water_cut })}
        ${card({ label: "Voidage replacement ratio", value: fixed(h.vrr, 2), help: help.vrr })}
      </dl></div>
      <div class="group"><h3>Since production began</h3><dl>
        ${card({ label: "Oil produced", value: fixed(h.cumulativeOil, 2), unit: "million Sm³", help: help.cum_oil })}
        ${card({ label: "Voidage replacement ratio", value: fixed(h.cumulativeVrr, 2), help: help.cum_vrr })}
      </dl></div>
      <p class="caption">${h.month === null ? "" : `${period} is the last complete month in the chosen dates. `}${wellNames(`Producing wells: ${list(h.producers)}. Injecting: ${list(h.injectors)}.`)}</p>`;
  });

  return [
    cards,
    section(
      heading("1. Production"),
      caption(by("field_production")),
      draw(field.production),
      shows(context, () => text.field_production_shows),
    ),
    section(
      heading("2. Voidage Replacement"),
      caption(by("voidage")),
      draw(field.voidage),
      shows(
        context,
        () => text.voidage_shows,
        () => text.voidage_limit,
      ),
    ),
    section(
      heading("3. Water Cut and Gas-Oil Ratio"),
      caption(by("phase")),
      draw(field.phase),
      shows(
        context,
        () => text.phase_shows,
        () => text.phase_allocation,
        () => text.phase_may_2008,
      ),
    ),
    section(
      heading("4. Injection Efficiency"),
      caption(() => text.efficiency_plotted),
      halves(draw(field.injectedAgainstOil), draw(field.efficiencyByYear)),
      shows(context, () => text.efficiency_shows),
    ),
    section(
      heading("5. Oil Rate Against Cumulative Oil"),
      caption(() => text.rate_cumulative_plotted),
      draw(field.rateAgainstCumulative),
      shows(context, () => text.rate_cumulative_shows),
    ),
  ];
}

// ------------------------------------------------------------------ well diagnostics

function wellPicker(context: Context): Part {
  const { data } = context;
  const group = (title: string, role: Life["role"]) => {
    const chips = data.wells.map((life, i) =>
      life.role === role
        ? `<button type="button" class="chip" data-life="${i}" aria-pressed="${life === context.life}" style="--well:${data.colours.wells[life.well]}">${life.well}</button>`
        : "",
    );
    return `<div role="group" aria-label="${title}"><span>${title}</span>${chips.join("")}</div>`;
  };
  const picker = block(
    "div",
    "picker",
    () => group("Producers", "producer") + group("Injectors", "injector"),
  );
  picker.element.addEventListener("click", (event) => {
    const chip = (event.target as HTMLElement).closest<HTMLElement>("[data-life]");
    if (chip) context.chooseLife(data.wells[Number(chip.dataset.life)]);
  });
  return picker;
}

function wellsPage(context: Context): Part[] {
  const { data, life } = context;
  const { text } = data;
  const producer = life.role === "producer";
  const inside = () => lifeInside(life, context.view.from, context.view.to);
  /** The chosen dates cut to the well's life, or the whole life when they miss it. */
  const view = (): View => {
    const [from, to] = inside() ?? [life.start, Math.min(life.end, data.end)];
    return { ...context.view, from, to };
  };

  const cards = block("div", "summary", () => {
    const found = summary(life, context.view.from, context.view.to);
    return found ? wellCards(context, found) : `<p class="note">${wellNames(text.outside[life.label])}</p>`;
  });
  const top = [wellPicker(context), section(heading(life.well), cards)];

  const whenInside = (parts: Part[]): Part => {
    const all = stack(...parts);
    return {
      element: all.element,
      update: () => {
        all.element.hidden = inside() === null;
        if (!all.element.hidden) all.update();
      },
    };
  };

  if (!producer) {
    const injection = section(
      heading("1. Injection"),
      caption(() => byResolution(context, text.injection)),
      chart(context, () => well.injection(data, life, view())),
    );
    return [...top, whenInside([injection])];
  }

  const events = block("div", "events", () => {
    const { from, to } = view();
    const found = life.events.filter((e) => e.end >= from && e.start <= to);
    return found.length
      ? found.map((e) => `<p><strong>${e.when}.</strong> ${wellNames(e.note)}</p>`).join("")
      : null;
  });
  const pressure = () => well.wellPressure(data, life, view());
  const buildUp = () => {
    const { from, to } = view();
    const periods = data.pressure.periods.filter(
      (p) => p.well === life.well && p.start >= from && p.start <= to,
    );
    const [speed] = buildUpSpeed(data.pressure, periods);
    return speed ? buildUpSentence(speed) : null;
  };
  const failed = () =>
    life.gauge_failed !== null && life.gauge_failed <= view().to
      ? `The gauge failed on ${longDay(life.gauge_failed)} and gave no reading after that.`
      : null;

  return [
    ...top,
    whenInside([
      section(
        heading("1. Production"),
        caption(() => byResolution(context, text.well_production[life.well])),
        chart(context, () => well.wellProduction(data, life, view())),
        events,
      ),
      section(
        heading("2. Water Cut and Gas-Oil Ratio"),
        caption(() => text.well_phase[life.well]),
        chart(context, () => well.wellPhase(data, life, view())),
      ),
      section(
        heading("3. Water Cut Against Cumulative Oil"),
        caption(() => text.well_cut_cumulative),
        chart(context, () => well.cutAgainstCumulative(data, life, view())),
      ),
      section(
        heading("4. Downhole Pressure"),
        caption(() => (pressure() ? text.well_pressure_plotted : null)),
        note(() => (pressure() ? null : text.no_gauge[life.well])),
        chart(context, pressure),
        paragraphs(
          () => text.shows,
          [
            () => pressure() && text.well_pressure_general,
            () => pressure() && buildUp(),
            () => pressure() && failed(),
          ],
        ),
      ),
    ]),
  ];
}

function wellCards({ data, life }: Context, s: Summary): string {
  const producer = life.role === "producer";
  const [volume, rate] = producer
    ? ["Oil produced", "Oil rate while flowing"]
    : ["Water injected", "Injection rate while injecting"];
  const help = data.text.well_cards;
  return `
    <div class="group"><dl>
      ${card({ label: volume, value: fixed(s.volume, 2), unit: "million Sm³", help: help[volume] })}
      ${card({ label: "Uptime", value: fixed(s.uptime, 1), unit: "%", help: help.Uptime })}
      ${card({ label: rate, value: fixed(s.rate), unit: "Sm³/d", help: help[rate] })}
    </dl></div>
    <p class="caption">${shortDay(s.from)} to ${shortDay(s.to)}, the part of ${wellNames(life.well)}'s life as ${producer ? "a producer" : "an injector"} inside the chosen dates.</p>`;
}

// ------------------------------------------------------------------ well comparison

function comparePage(context: Context): Part[] {
  const { data } = context;
  const { text } = data;
  const draw = (spec: (data: Volve, view: View) => Spec) => chart(context, () => spec(data, context.view));

  const rates = () => well.rateByYearChart(data, context.view);
  const bars = (title: string, pick: (s: Summary) => number, decimals: number, full?: number) =>
    block("div", "ranking", () => {
      const rows = data.wells
        .filter((life) => life.role === "producer")
        .flatMap((life) => {
          const found = summary(life, context.view.from, context.view.to);
          return found ? { well: life.well, value: pick(found) } : [];
        })
        .sort((a, b) => b.value - a.value);
      const top = full ?? Math.max(...rows.map((r) => r.value));
      return `<h3>${title}</h3><ul>${rows
        .map(
          (r) =>
            `<li><span>${r.well}</span><i style="--share:${top ? r.value / top : 0};--well:${data.colours.wells[r.well]}"></i><b>${fixed(r.value, decimals)}</b></li>`,
        )
        .join("")}</ul>`;
    });

  return [
    section(
      heading("1. Oil Rate by Well"),
      caption(() => byResolution(context, text.comparison_rate)),
      draw(well.oilByWell),
      shows(context, () => text.comparison_shows),
    ),
    section(
      heading("2. Water Cut by Well"),
      caption(() => byResolution(context, text.comparison_cut)),
      draw(well.cutByWell),
    ),
    section(
      heading("3. Well Rankings"),
      caption(() => text.rankings_plotted),
      halves(
        bars("Oil produced (million Sm³)", (s) => s.volume, 2),
        bars("Uptime (% of hours)", (s) => s.uptime, 1, 100),
      ),
    ),
    section(
      heading("4. Oil Rate While Flowing, by Year"),
      caption(() => (rates() ? text.rate_by_year_plotted : null)),
      note(() => (rates() ? null : text.no_flow)),
      chart(context, rates),
      shows(context, () => text.rate_by_year_shows),
    ),
    section(
      heading("5. Activity by Well"),
      caption(() => text.activity_plotted),
      draw(well.activity),
    ),
  ];
}

// ------------------------------------------------------------------ reservoir pressure

/** Shut-in periods on show, kept while a visitor moves between pages. */
const chosen = new Set(["F-14, from 14 Aug 2012 (32 days)", "F-15 D, from 26 Nov 2014 (36 days)"]);

function periodPicker(
  context: Context,
  changed: () => void,
): { part: Part; periods: () => Volve["pressure"]["periods"] } {
  const { data } = context;
  const available = () =>
    data.pressure.periods.filter(
      (p) => p.readings >= 5 && p.start >= context.view.from && p.start <= context.view.to,
    );
  const periods = () => {
    const found = available();
    const picked = found.filter((p) => chosen.has(well.periodName(p)));
    return picked.length || chosen.size === 0 ? picked : found.slice(0, 2);
  };
  const part = block("div", "periods", () => {
    const all = available();
    if (!all.length) return null;
    const shown = periods();
    const rest = all.filter((p) => !shown.includes(p));
    const groups = [...new Set(rest.map((p) => p.well))].map(
      (name) =>
        `<optgroup label="${name}">${rest
          .filter((p) => p.well === name)
          .map(
            (p) =>
              `<option value="${well.periodName(p)}">${shortDay(p.start)} (${p.end - p.start + 1} days)</option>`,
          )
          .join("")}</optgroup>`,
    );
    const colour = (name: string) => `--well:${data.colours.wells[name]}`;
    return `
      <select aria-label="Add a shut-in period"><option value="">Add a shut-in period</option>${groups.join("")}</select>
      ${shown.map((p) => `<button type="button" class="chip" data-period="${well.periodName(p)}" aria-label="Remove ${well.periodName(p)}" style="${colour(p.well)}">${well.periodName(p)}<span aria-hidden="true">×</span></button>`).join("")}`;
  });
  const choose = (edit: () => void) => {
    const current = periods().map(well.periodName);
    chosen.clear();
    current.forEach((name) => chosen.add(name));
    edit();
    changed();
  };
  part.element.addEventListener("change", (event) => {
    const { value } = event.target as HTMLSelectElement;
    if (value) choose(() => chosen.add(value));
  });
  part.element.addEventListener("click", (event) => {
    const name = (event.target as HTMLElement).closest<HTMLElement>("[data-period]")?.dataset.period;
    if (name) choose(() => chosen.delete(name));
  });
  return { part, periods };
}

function pressurePage(context: Context): Part[] {
  const { data } = context;
  const { text } = data;
  const inside = () =>
    data.pressure.periods.filter((p) => p.start >= context.view.from && p.start <= context.view.to);
  const readings = () => {
    const spec = well.shutInByWell(data, context.view);
    return spec.panels[0].series.length ? spec : null;
  };
  const pairs = () => sameDayPairs(data.pressure, context.view.from, context.view.to);

  const picker = periodPicker(context, () => {
    picker.part.update();
    curves.update();
  });
  const curves = chart(context, () => {
    const periods = picker.periods();
    return periods.length ? well.buildUps(data, periods) : null;
  });

  const speeds = () => buildUpSpeed(data.pressure, inside());
  const speedTable = block("div", "table", () => {
    const rows = speeds();
    if (!rows.length) return null;
    return table(
      ["Well", "Periods", "Rise, day 1 to 2 (bar)", "Rise, day 2 to 3 (bar)", "Longest (days)"],
      rows.map((r) => [
        wellNames(r.well),
        String(r.periods),
        fixed(r.secondDay, 2),
        fixed(r.thirdDay, 2),
        String(r.longest),
      ]),
    );
  });
  const pairTable = block("div", "table", () => {
    const rows = pairs();
    if (!rows.length) return null;
    const dates = (first: number, last: number) => {
      const [a, b] = [shortMonth(monthOf(first)), shortMonth(monthOf(last))];
      return a === b ? a : `${a} to ${b}`;
    };
    return table(
      ["Wells", "Shared days", "Median difference (bar)", "Largest difference (bar)"],
      rows.map((r) => [
        `${wellNames(`${r.a} minus ${r.b}`)}<small>${dates(r.first, r.last)}</small>`,
        String(r.days),
        fixed(r.median, 1),
        fixed(r.largest, 1),
      ]),
    );
  });

  return [
    section(
      heading("1. Shut-In Pressure by Well"),
      caption(() => (readings() ? text.shut_in_plotted : null)),
      note(() => (readings() ? null : text.no_shut_in)),
      chart(context, readings),
      shows(context, () => (readings() ? text.shut_in_shows : null)),
    ),
    section(
      heading("2. Build-Up After Shutting In"),
      caption(() => (speeds().length ? text.build_up_plotted : null)),
      note(() => (speeds().length ? null : text.no_build_up)),
      picker.part,
      curves,
      speedTable,
      shows(context, () => (speeds().length ? text.build_up_shows : null)),
    ),
    section(
      heading("3. Same-Day Shut-In Readings"),
      caption(() => (pairs().length ? text.same_day_plotted : null)),
      note(() => (pairs().length ? null : text.no_same_day)),
      chart(context, () => well.sameDay(data, context.view)),
      pairTable,
      shows(context, () => (pairs().length ? text.same_day_shows : null)),
    ),
  ];
}

// ------------------------------------------------------------------

export const PAGES: Record<
  Page,
  { title: string; short: string; intro: string; parts: (context: Context) => Part[] }
> = {
  field: { title: "Field Overview", short: "Field", intro: "field_intro", parts: fieldPage },
  wells: { title: "Well Diagnostics", short: "Wells", intro: "single_well_intro", parts: wellsPage },
  compare: { title: "Well Comparison", short: "Compare", intro: "comparison_intro", parts: comparePage },
  pressure: { title: "Reservoir Pressure", short: "Pressure", intro: "reservoir_intro", parts: pressurePage },
};

/** Fills `main` with a page and returns how to bring it up to date. */
export function open(page: Page, context: Context, main: HTMLElement): () => void {
  const { title, intro, parts } = PAGES[page];
  const all = [
    block("h1", "", () => title),
    block("p", "intro", () => markdown(context.data.text[intro])),
    ...parts(context),
  ];
  main.replaceChildren(...all.map((p) => p.element));
  const update = () => all.forEach((p) => p.update());
  update();
  return update;
}
