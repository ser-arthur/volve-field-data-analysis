import type { Values, Volve } from "./data";
import { dayOf, fromIso, longDay, monthEnd, monthOf, monthStart, shortDay, toIso, yearOf } from "./dates";

const GRAB = 22;

/** The date range: two date fields, a slider over the field's oil rate, and a button for each year. */
export class RangeControl {
  private from: number;
  private to: number;
  private readonly track: HTMLElement;

  constructor(
    private readonly root: HTMLElement,
    private readonly data: Volve,
    private readonly changed: (from: number, to: number) => void,
  ) {
    this.from = data.start;
    this.to = data.end;
    root.innerHTML = this.markup();
    this.track = root.querySelector(".track")!;
    this.listen();
    this.show(this.from, this.to);
  }

  show(from: number, to: number): void {
    this.from = from;
    this.to = to;
    this.track.style.setProperty("--from", `${this.share(from) * 100}%`);
    this.track.style.setProperty("--to", `${this.share(to + 1) * 100}%`);
    for (const [end, day] of [
      ["from", from],
      ["to", to],
    ] as const) {
      const field = this.root.querySelector<HTMLInputElement>(`input[name=${end}]`)!;
      if (field !== document.activeElement) field.value = toIso(day);
      field.previousElementSibling!.textContent = shortDay(day);
      const thumb = this.root.querySelector(`[data-thumb=${end}]`)!;
      thumb.setAttribute("aria-valuenow", String(day));
      thumb.setAttribute("aria-valuetext", longDay(day));
    }
    this.root.querySelectorAll<HTMLElement>("[data-year]").forEach((button) => {
      const [first, last] = this.year(Number(button.dataset.year));
      button.setAttribute("aria-pressed", String(first === from && last === to));
    });
    this.root.querySelector<HTMLElement>(".whole")!.hidden = from === this.data.start && to === this.data.end;
  }

  private share(day: number): number {
    return (day - this.data.start) / (this.data.end + 1 - this.data.start);
  }

  private year(year: number): [number, number] {
    return [Math.max(this.data.start, dayOf(year)), Math.min(this.data.end, dayOf(year, 11, 31))];
  }

  private markup(): string {
    const { start, end, field } = this.data;
    const oil = (field.monthly.oil as Values).map((v) => v ?? 0);
    const peak = Math.max(...oil);
    const outline = oil.map((v, i) => `${(i / (oil.length - 1)) * 100} ${30 - (v / peak) * 28}`);
    const years = Array.from({ length: yearOf(end) - yearOf(start) + 1 }, (_, i) => yearOf(start) + i);
    const date = (name: string, label: string) =>
      `<label class="date"><span></span><input type="date" name="${name}" aria-label="${label}" min="${toIso(start)}" max="${toIso(end)}" required></label>`;
    const thumb = (name: string, label: string) =>
      `<span class="thumb" data-thumb="${name}" role="slider" tabindex="0" aria-label="${label}" aria-valuemin="${start}" aria-valuemax="${end}"></span>`;
    return `
      <div class="label"><span>Date range</span><button class="whole" type="button">Show all</button></div>
      <div class="dates">${date("from", "First day")}${date("to", "Last day")}</div>
      <div class="track">
        <svg viewBox="0 0 100 30" preserveAspectRatio="none" aria-hidden="true"><path d="M0 30L${outline.join("L")}L100 30Z"/></svg>
        <span class="rail"></span>${thumb("from", "First day")}${thumb("to", "Last day")}
      </div>
      <div class="years">${years.map((y) => `<button type="button" data-year="${y}" aria-label="Show ${y}"><span>20</span>${String(y).slice(2)}</button>`).join("")}</div>
      <p class="hint">Dragging across a time chart also sets the dates.</p>`;
  }

  private set(from: number, to: number): void {
    const { start, end } = this.data;
    from = Math.min(Math.max(from, start), end);
    to = Math.max(Math.min(to, end), start);
    if (from > to || (from === this.from && to === this.to)) return;
    this.show(from, to);
    this.changed(from, to);
  }

  /** Dragging moves in whole months. The date fields take any day. */
  private setEnd(end: string, day: number): void {
    if (end === "from")
      this.set(Math.min(monthStart(monthOf(day + 15)), monthStart(monthOf(this.to))), this.to);
    else this.set(this.from, Math.max(monthEnd(monthOf(day - 15)), monthEnd(monthOf(this.from))));
  }

  private listen(): void {
    let drag: { mode: string; day: number; from: number; to: number } | null = null;
    const dayAt = (event: PointerEvent) => {
      const box = this.track.getBoundingClientRect();
      const share = Math.min(1, Math.max(0, (event.clientX - box.left) / box.width));
      return Math.round(this.data.start + share * (this.data.end - this.data.start));
    };

    this.track.addEventListener("pointerdown", (event) => {
      event.preventDefault();
      this.track.setPointerCapture(event.pointerId);
      const box = this.track.getBoundingClientRect();
      const px = event.clientX - box.left;
      const [a, b] = [this.share(this.from) * box.width, this.share(this.to + 1) * box.width];
      const nearest = Math.abs(px - a) < Math.abs(px - b) || (a === b && px < a) ? "from" : "to";
      const near = Math.min(Math.abs(px - a), Math.abs(px - b)) < GRAB;
      const whole = this.from === this.data.start && this.to === this.data.end;
      const mode = !near && px > a && px < b && !whole ? "both" : nearest;
      drag = { mode, day: dayAt(event), from: this.from, to: this.to };
      this.root.querySelector<HTMLElement>(`[data-thumb=${nearest}]`)!.focus({ preventScroll: true });
      if (mode !== "both" && !near) this.setEnd(mode, drag.day);
    });
    this.track.addEventListener("pointermove", (event) => {
      if (!drag) return;
      const day = dayAt(event);
      if (drag.mode !== "both") return this.setEnd(drag.mode, day);
      const [first, last] = [monthOf(drag.from), monthOf(drag.to)];
      const [low, high] = [monthOf(this.data.start) - first, monthOf(this.data.end) - last];
      const shift = Math.min(high, Math.max(low, Math.round((day - drag.day) / 30.44)));
      this.set(monthStart(first + shift), monthEnd(last + shift));
    });
    const release = () => (drag = null);
    this.track.addEventListener("pointerup", release);
    this.track.addEventListener("pointercancel", release);

    this.track.addEventListener("keydown", (event) => {
      const end = (event.target as HTMLElement).dataset.thumb;
      const months = { ArrowLeft: -1, ArrowDown: -1, ArrowRight: 1, ArrowUp: 1, PageDown: -12, PageUp: 12 }[
        event.key
      ];
      if (!end || !months) return;
      event.preventDefault();
      const month = monthOf(end === "from" ? this.from : this.to) + months;
      if (end === "from") this.set(Math.min(monthStart(month), monthStart(monthOf(this.to))), this.to);
      else this.set(this.from, Math.max(monthEnd(month), monthEnd(monthOf(this.from))));
    });

    this.root.querySelectorAll<HTMLInputElement>("input").forEach((field) => {
      field.addEventListener("change", () => {
        if (!field.validity.valid) return;
        const day = fromIso(field.value);
        if (field.name === "from") this.set(day, Math.max(day, this.to));
        else this.set(Math.min(day, this.from), day);
      });
      field.addEventListener(
        "blur",
        () => (field.value = toIso(field.name === "from" ? this.from : this.to)),
      );
    });
    this.root.addEventListener("click", (event) => {
      const button = (event.target as HTMLElement).closest("button");
      if (!button) return;
      if (button.dataset.year) this.set(...this.year(Number(button.dataset.year)));
      if (button.classList.contains("whole")) this.set(this.data.start, this.data.end);
    });
  }
}
