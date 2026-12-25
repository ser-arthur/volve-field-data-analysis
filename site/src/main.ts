import "./style.css";
import { load, type Volve } from "./data";
import { fromIso, monthOf, shortDay, shortMonth, toIso } from "./dates";
import { open, PAGES, type Page } from "./pages";
import { RangeControl } from "./range";
import { markdown } from "./words";

/** Monthly averages need at least this many months to draw a line worth reading. */
const MONTHLY_FROM = 3;

const CALENDAR =
  '<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M2 3.5h12v10H2zM2 6.5h12M5 2v3M11 2v3"/></svg>';

interface State {
  page: Page;
  life: number;
  from: number;
  to: number;
  daily: boolean;
}

const find = <T extends HTMLElement>(selector: string) => document.querySelector<T>(selector)!;

function start(data: Volve): void {
  const main = find("main");
  const nav = find("nav");
  const bar = find(".bar");
  const toggle = find<HTMLButtonElement>(".open-dates");
  const resolution = find(".resolution");
  const defaults: State = {
    page: "field",
    life: data.wells.findIndex((life) => life.label === "F-14"),
    from: data.start,
    to: data.end,
    daily: false,
  };
  let state = read();
  let refresh = () => {};
  let queued = false;

  // The address keeps the page, well and dates, so a view can be shared or bookmarked.
  function read(): State {
    const [page, query] = location.hash.slice(1).split("?");
    const params = new URLSearchParams(query);
    const day = (name: string, fallback: number) => {
      const value = fromIso(params.get(name) ?? "");
      return value >= data.start && value <= data.end ? value : fallback;
    };
    const [from, to] = [day("from", data.start), day("to", data.end)];
    const life = data.wells.findIndex((l) => l.label === params.get("well"));
    return {
      page: page in PAGES ? (page as Page) : defaults.page,
      life: life < 0 ? defaults.life : life,
      from: Math.min(from, to),
      to: Math.max(from, to),
      daily: params.get("values") === "daily",
    };
  }

  function address(next: State): string {
    const params = new URLSearchParams();
    if (next.page === "wells") params.set("well", data.wells[next.life].label);
    if (next.from !== defaults.from) params.set("from", toIso(next.from));
    if (next.to !== defaults.to) params.set("to", toIso(next.to));
    if (next.daily) params.set("values", "daily");
    return `#${next.page}${params.size ? `?${params}` : ""}`;
  }

  const isShort = () => monthOf(state.to) - monthOf(state.from) + 1 < MONTHLY_FROM;
  const context = {
    data,
    get view() {
      return { from: state.from, to: state.to, daily: state.daily || isShort() };
    },
    get life() {
      return data.wells[state.life];
    },
    chooseLife: (life: Volve["wells"][number]) => {
      go({ life: data.wells.indexOf(life) });
      find('.picker [aria-pressed="true"]').focus({ preventScroll: true });
    },
    zoom: (from: number, to: number) =>
      change({ from: Math.max(from, data.start), to: Math.min(to, data.end) }),
  };

  const range = new RangeControl(find(".range"), data, (from, to) => change({ from, to }));

  /** Opens a page or a well. Each one is a step the back button returns to. */
  function go(next: Partial<State>): void {
    const page = state.page;
    state = { ...state, ...next };
    history.pushState(null, "", address(state));
    render();
    if (state.page !== page) scrollTo(0, 0);
  }

  /** Changes the dates or the resolution on the page that is open. */
  function change(next: Partial<State>): void {
    state = { ...state, ...next };
    if (queued) return;
    queued = true;
    requestAnimationFrame(() => {
      queued = false;
      history.replaceState(null, "", address(state));
      refresh();
      showControls();
    });
  }

  function render(): void {
    refresh = open(state.page, context, main);
    document.title = `${PAGES[state.page].title}, Volve Field Analytics`;
    showControls();
  }

  function showControls(): void {
    nav.querySelectorAll<HTMLAnchorElement>("a").forEach((link) => {
      const page = link.dataset.page as Page;
      link.href = address({ ...state, page });
      link.ariaCurrent = page === state.page ? "page" : null;
    });
    range.show(state.from, state.to);
    const { daily } = context.view;
    resolution.querySelectorAll<HTMLInputElement>("input").forEach((input) => {
      input.checked = (input.value === "daily") === daily;
      input.disabled = isShort();
    });
    resolution.querySelector<HTMLElement>("p")!.hidden = !isShort();
    const whole = state.from === data.start && state.to === data.end;
    const dates = isShort()
      ? `${shortDay(state.from)} to ${shortDay(state.to)}`
      : `${shortMonth(monthOf(state.from))} to ${shortMonth(monthOf(state.to))}`;
    toggle.innerHTML = `${CALENDAR}<span class="chosen${whole ? "" : " narrowed"}">${dates}</span><span>${daily ? "Daily" : "Monthly"}</span>`;
  }

  function showPanel(visible: boolean): void {
    bar.classList.toggle("open", visible);
    toggle.setAttribute("aria-expanded", String(visible));
  }

  nav.innerHTML = (Object.keys(PAGES) as Page[])
    .map((page) => {
      const { title, short } = PAGES[page];
      return `<a data-page="${page}" data-short="${short}"><span>${title}</span></a>`;
    })
    .join("");
  nav.addEventListener("click", (event) => {
    const link = (event.target as HTMLElement).closest<HTMLElement>("[data-page]");
    if (!link || event.metaKey || event.ctrlKey || event.shiftKey) return;
    event.preventDefault();
    showPanel(false);
    go({ page: link.dataset.page as Page });
  });
  resolution.addEventListener("change", (event) =>
    change({ daily: (event.target as HTMLInputElement).value === "daily" }),
  );
  toggle.addEventListener("click", () => showPanel(!bar.classList.contains("open")));
  document.addEventListener("pointerdown", (event) => {
    if (!bar.contains(event.target as Node)) showPanel(false);
  });
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") showPanel(false);
  });
  addEventListener("popstate", () => {
    state = read();
    render();
  });
  document.addEventListener("click", showMeaning);

  find("footer").innerHTML = markdown(data.text.credit);
  render();
}

/** The question mark on a card shows and hides what its figure means. */
function showMeaning(event: Event): void {
  const pressed = (event.target as HTMLElement).closest(".help");
  document.querySelectorAll(".help").forEach((button) => {
    const opened = button === pressed && button.getAttribute("aria-expanded") === "false";
    button.setAttribute("aria-expanded", String(opened));
  });
}

load().then(start, (error: Error) => {
  find("main").innerHTML = `<p class="note">${error.message} Reload the page to try again.</p>`;
});
