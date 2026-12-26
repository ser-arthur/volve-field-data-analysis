import type { BuildUpSpeed } from "./measures";
import { fixed } from "./scales";

const LEVELS_OFF_BELOW = 1;

const escape = (text: string) => text.replace(/&/g, "&amp;").replace(/</g, "&lt;");

/** Keeps a well's name on one line: F-14, F-15 D. */
export const wellNames = (html: string): string =>
  html.replace(/\bF-\d+(?: [CD]\b)?/g, '<span class="well">$&</span>');

/** Bold text and links, the only markdown the page text uses. */
export const markdown = (text: string): string =>
  wellNames(escape(text))
    .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
    .replace(/\[(.+?)\]\((.+?)\)/g, '<a href="$2">$1</a>')
    .replace(/ {2}\n/g, "<br>");

/** F-12, F-11 and F-5 */
export const list = (names: string[]): string =>
  names.length > 1 ? `${names.slice(0, -1).join(", ")} and ${names[names.length - 1]}` : (names[0] ?? "none");

/** How fast a well's pressure builds back, from its median day-to-day rise over its shut-in periods. */
export function buildUpSentence({ well, periods, secondDay, thirdDay }: BuildUpSpeed): string | null {
  if (Number.isNaN(secondDay)) return null;
  const counted = `${periods} shut-in period${periods === 1 ? "" : "s"}`;
  if (secondDay < LEVELS_OFF_BELOW) {
    return (
      `From the first to the second full day shut in, ${well}'s pressure rose by a median of ` +
      `${fixed(secondDay, 2)} bar over ${counted}: it levels off within a day.`
    );
  }
  const third = Number.isNaN(thirdDay) ? "" : `, and by ${fixed(thirdDay, 1)} bar on the third`;
  return (
    `${well}'s pressure was still rising on the second day shut in, by a median of ` +
    `${fixed(secondDay, 1)} bar${third}, over ${counted}.`
  );
}
