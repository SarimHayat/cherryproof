import type { Stage } from "@/features/hiring/api";
import { COLUMNS } from "@/features/hiring/stages";
import type { MessageKind } from "./api";

/** What someone can write about. Whether an interview has a date is seen from the board. */
export type Topic = Exclude<MessageKind, "interview_no_date">;

export const TOPICS: Record<Topic, string> = {
  first_contact: "First contact",
  interview: "Interview",
  offer: "Offer",
  rejection: "Rejection",
};

/** What there is to write to someone at this stage. */
export const USUAL: Record<Stage, Topic> = {
  shortlisted: "first_contact",
  contacted: "interview",
  interview: "interview",
  offer: "offer",
  hired: "offer",
  not_selected: "rejection",
};

const LEADS_TO: Record<Topic, Stage> = {
  first_contact: "contacted",
  interview: "interview",
  offer: "offer",
  rejection: "not_selected",
};

/** Where someone goes once this is sent, or null when they are there or further already. */
export function moveAfter(topic: Topic, stage: Stage): Stage | null {
  const next = LEADS_TO[topic];
  if (next === stage) return null;
  const place = (one: Stage) => COLUMNS.findIndex((column) => column === one);
  return next === "not_selected" || place(stage) < place(next) ? next : null;
}

const SENT: Record<Topic, string> = {
  first_contact: "Sent a first message",
  interview: "Sent an interview invitation",
  offer: "Sent an offer",
  rejection: "Sent a rejection",
};

export type Way = "email" | "WhatsApp" | "copy";

/** The note on the board. Nobody knows where a copied text went. */
export const noteFor = (topic: Topic, way: Way) =>
  way === "copy" ? SENT[topic] : `${SENT[topic]} by ${way}`;

export const isAhead = (moment: string | null) => moment !== null && new Date(moment) > new Date();
