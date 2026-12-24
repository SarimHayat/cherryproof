import type { HiringDetail, HiringPerson, Stage } from "./api";

/** The columns of the board, in the order people go through them. */
export const COLUMNS = ["shortlisted", "contacted", "interview", "offer", "hired"] as const;

export const STAGES: Record<Stage, string> = {
  shortlisted: "Shortlisted",
  contacted: "Contacted",
  interview: "Interview",
  offer: "Offer",
  hired: "Hired",
  not_selected: "Not selected",
};

/** After this many days without a note or a move, the board says that someone is waiting. */
const PATIENCE = 5;

const midnight = (moment: Date) => new Date(moment).setHours(0, 0, 0, 0);

/** Whole days on the calendar, so yesterday evening is one day ago this morning. */
export const daysSince = (moment: string, now = new Date()) =>
  Math.max(0, Math.round((midnight(now) - midnight(new Date(moment))) / 86_400_000));

/** How many days nothing has happened, or null when there is no hurry. */
export function waitingDays(person: HiringPerson, now = new Date()): number | null {
  if (person.stage === "hired" || person.stage === "not_selected") return null;
  if (person.stage === "interview" && person.interview_at) return null;
  const days = daysSince(person.last_activity, now);
  return days > PATIENCE ? days : null;
}

export function hereSince(person: HiringPerson, now = new Date()): string {
  const days = daysSince(person.since, now);
  if (days === 0) return "Here since today";
  return days === 1 ? "Here since yesterday" : `Here for ${days} days`;
}

/** Where someone was before they were not selected. */
export function stageBefore({ entries }: HiringDetail): Stage {
  const moves = entries.flatMap(({ stage }) => stage ?? []);
  return moves.slice(moves.indexOf("not_selected") + 1)[0] ?? "shortlisted";
}

const day = (weekday: "short" | "long", month: "short" | "long") =>
  new Intl.DateTimeFormat("en-GB", { weekday, day: "numeric", month });
const SHORT = day("short", "short");
const LONG = day("long", "long");
const TIME = new Intl.DateTimeFormat("en-GB", { hour: "2-digit", minute: "2-digit" });

// The comma after the weekday differs between browsers, so it is taken out.
const moment = (format: Intl.DateTimeFormat, value: string) =>
  `${format.format(new Date(value)).replace(",", "")}, ${TIME.format(new Date(value))}`;

export const shortMoment = (value: string) => moment(SHORT, value);
export const longMoment = (value: string) => moment(LONG, value);

/** The form a date and time field uses, in the time zone of the reader. */
export function fieldValue(value: string): string {
  const at = new Date(value);
  return new Date(at.getTime() - at.getTimezoneOffset() * 60_000).toISOString().slice(0, 16);
}
