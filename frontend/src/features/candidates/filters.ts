/** The filters live in the page address, so a filtered list can be bookmarked and "back" works. */

export const EXPERIENCE = {
  "0-2": { label: "Less than 2 years", query: { under_years: "2" } },
  "2-5": { label: "2 to 5 years", query: { min_years: "2", under_years: "5" } },
  "5-10": { label: "5 to 10 years", query: { min_years: "5", under_years: "10" } },
  "10-": { label: "10 years or more", query: { min_years: "10" } },
} as const;

export interface Filters {
  text: string;
  skills: string[];
  experience: keyof typeof EXPERIENCE | "";
  job: string;
}

export function readFilters(address: URLSearchParams): Filters {
  const experience = address.get("experience") ?? "";
  return {
    text: address.get("q") ?? "",
    skills: address.getAll("skill"),
    experience: Object.hasOwn(EXPERIENCE, experience) ? (experience as Filters["experience"]) : "",
    job: address.get("job") ?? "",
  };
}

export function toAddress(filters: Filters): URLSearchParams {
  const address = new URLSearchParams();
  if (filters.text) address.set("q", filters.text);
  for (const skill of filters.skills) address.append("skill", skill);
  if (filters.experience) address.set("experience", filters.experience);
  if (filters.job) address.set("job", filters.job);
  return address;
}

/** The same filters, in the words the API uses. */
export function toQuery(filters: Filters): string {
  const query = new URLSearchParams(
    filters.experience ? EXPERIENCE[filters.experience].query : undefined,
  );
  if (filters.text) query.set("q", filters.text);
  for (const skill of filters.skills) query.append("skill", skill);
  if (filters.job) query.set("job_id", filters.job);
  return query.toString();
}
