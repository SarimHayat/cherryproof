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
export const PATIENCE = 5;

/** The dashboard lists interviews up to this many days ahead. */
export const AHEAD = 7;

const midnight = (moment: Date) => new Date(moment).setHours(0, 0, 0, 0);

/** Whole days on the calendar, so tomorrow morning is one day away this evening. */
const daysUntil = (moment: string, now: Date) =>
  Math.round((midnight(new Date(moment)) - midnight(now)) / 86_400_000);

export const daysSince = (moment: string, now = new Date()) =>
  Math.max(0, -daysUntil(moment, now));

export const isOver = (moment: string, now = new Date()) => new Date(moment) < now;

/** How many days nothing has happened, or null when there is no hurry. */
export function waitingDays(person: HiringPerson, now = new Date()): number | null {
  if (person.stage === "hired" || person.stage === "not_selected") return null;
  if (person.stage === "interview" && person.interview_at) return null;
  const days = daysSince(person.last_activity, now);
  return days > PATIENCE ? days : null;
}

/** What the dashboard shows from all boards: interviews that are near, and who to follow up with. */
export function agenda<Person extends HiringPerson>(people: Person[], now = new Date()) {
  const date = (person: Person) => (person.stage === "interview" && person.interview_at) || null;
  const since = (person: Person) => Date.parse(date(person) ?? person.last_activity);
  const sorted = people.toSorted((a, b) => since(a) - since(b));
  return {
    interviews: sorted.filter((person) => {
      const at = date(person);
      return at && !isOver(at, now) && daysUntil(at, now) <= AHEAD;
    }),
    followUps: sorted.filter((person) => {
      const at = date(person);
      return at ? isOver(at, now) : waitingDays(person, now) !== null;
    }),
  };
}

export function hereSince(person: HiringPerson, now = new Date()): string {
  const days = daysSince(person.since, now);
  if (days === 0) return "Here since today";
  return days === 1 ? "Here since yesterday" : `Here for ${days} days`;
}

/** How long it took from the shortlist to the job. */
export function hiredAfter(person: HiringPerson): string {
  // Someone who left the shortlist and came back later has a date that says nothing about this.
  if (Date.parse(person.shortlisted_at) > Date.parse(person.since)) return hereSince(person);
  const days = daysSince(person.shortlisted_at, new Date(person.since));
  if (days === 0) return "Hired on the day of the shortlist";
  return `Hired ${days} ${days === 1 ? "day" : "days"} after the shortlist`;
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

/** The same, but the days closest to now are called by their name. */
export function interviewTime(value: string, now = new Date()): string {
  const name = { "-1": "yesterday", 0: "today", 1: "tomorrow" }[daysUntil(value, now)];
  return name ? `${name}, ${TIME.format(new Date(value))}` : shortMoment(value);
}

export const longMoment = (value: string) => moment(LONG, value);

/** The form a date and time field uses, in the time zone of the reader. */
export function fieldValue(value: string): string {
  const at = new Date(value);
  return new Date(at.getTime() - at.getTimezoneOffset() * 60_000).toISOString().slice(0, 16);
}
