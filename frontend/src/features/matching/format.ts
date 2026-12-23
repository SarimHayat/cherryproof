import type { ComponentName, Decision, MatchDetail, MatchSummary } from "./api";

export const percent = (share: number) => `${Math.round(share * 100)}%`;

export const nameOf = (candidate: { candidate_name: string | null }) =>
  candidate.candidate_name ?? "Name not found";

export const partOf = (match: MatchDetail | MatchSummary, name: ComponentName) =>
  match.components.find((part) => part.name === name)!;

export const DECISIONS: Record<Decision, string> = {
  shortlist: "Shortlist",
  maybe: "Maybe",
  no: "No",
};

/** One decimal at most: "2.5 years". More would suggest the dates are more exact than they are. */
export function formatYears(years: number): string {
  const rounded = Math.round(years * 10) / 10;
  return `${rounded} ${rounded === 1 ? "year" : "years"}`;
}

export const CONFIDENCE: Record<MatchDetail["confidence"], string> = {
  high: "Plenty to go on",
  medium: "Some gaps",
  low: "Little to go on",
};

export const REASONS: Record<MatchDetail["confidence_reasons"][number], string> = {
  empty_resume: "No skills or jobs were found in this resume.",
  few_skills_requested: "The job asks for fewer than three skills, so each one counts heavily.",
  unchecked_requirements: "A third or more of the job's skills are marked “Check this”.",
  unclear_resume: "A third or more of the resume's details are marked “Check this”.",
  missing_dates: "A relevant job has no dates, so its time could not be counted.",
  approximate_dates: "A relevant job gives only years, so its length is approximate.",
  component_not_applicable: "The job gives one part of the score nothing to measure.",
};
