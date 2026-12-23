const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

/** "2021-03" becomes "Mar 2021". A year on its own stays a year. */
export function formatDate(value: string): string {
  const [year, month] = value.split("-");
  return month ? `${MONTHS[Number(month) - 1]} ${year}` : `${year}`;
}

export function formatPeriod(start?: string | null, end?: string | null, current = false) {
  const last = current ? "present" : end && formatDate(end);
  if (start && last) return `${formatDate(start)} to ${last}`;
  if (start) return `From ${formatDate(start)}`;
  return last ? last.replace("present", "Present") : null;
}

export function formatMonths(months: number): string {
  const years = Math.floor(months / 12);
  const rest = months % 12;
  const parts = [];
  if (years) parts.push(`${years} ${years === 1 ? "year" : "years"}`);
  if (rest) parts.push(`${rest} ${rest === 1 ? "month" : "months"}`);
  return parts.join(" ") || "Unknown";
}

const DAY = new Intl.DateTimeFormat("en-GB", { day: "numeric", month: "short", year: "numeric" });

/** A date such as "2026-11-02", or a moment, which is shown in the reader's time zone. */
export const formatDay = (value: string) =>
  DAY.format(new Date(value.length === 10 ? `${value}T00:00` : value));

/** Today where the reader is, in the form a date field uses. */
export const today = () => new Date().toLocaleDateString("sv-SE");

/** Year-only dates make a total approximate, and it must not look exact. */
export function formatExperience(total: { total_months: number; total_is_approximate: boolean }) {
  if (total.total_months === 0) return "Experience unknown";
  return `${total.total_is_approximate ? "About " : ""}${formatMonths(total.total_months)} worked`;
}
