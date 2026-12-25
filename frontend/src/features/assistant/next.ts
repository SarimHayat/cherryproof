import type { Turn } from "./api";

const MOST = 3;
export const MISSING = "Which required skills are commonly missing?";
export const SCORES = "How are scores calculated?";

interface Known {
  /** The skills in the profiles, the most common one first. */
  skills: string[];
  /** A job to ask about when the conversation has none. */
  job?: string;
}

/**
 * What to ask after the newest answer. Every question here is one that the rules of the assistant
 * understand, and none was asked before in this conversation.
 */
export function nextQuestions(turns: Turn[], { skills, job }: Known): string[] {
  const last = turns.at(-1);
  if (!last?.answer || last.answer.choices.length > 0) return [];
  const { intent, records, candidate_ids: people, job_id: jobId } = last.answer;
  const [name] = records
    .filter((record) => record.candidate_id && record.title !== "Name not found")
    .map((record) => record.title);
  const asked = turns.map((turn) => turn.question.toLowerCase());
  const fits = jobId ? "Who fits best for this job?" : job && `Who fits best for ${job}?`;
  const compare = people.length > 1 && (jobId || !job ? "Compare them" : `Compare them for ${job}`);
  const explain = name && `Explain the score of ${name}`;
  const summary = name && `Summarize ${name}`;
  const other = skills.find(
    (skill) => !asked.some((question) => question.includes(skill.toLowerCase())),
  );
  const narrower = people.length > 1 && other && `Which of them know ${other}?`;

  const fitting: Partial<Record<typeof intent, (string | false | undefined)[]>> = {
    find: [compare, narrower, summary],
    check: [compare, narrower, summary],
    rank: [compare, explain, MISSING],
    compare: [explain, narrower, MISSING],
    summarize: [name && `Which skills are missing for ${name}?`, compare, fits],
    explain: name ? [`Which skills are missing for ${name}?`, summary, fits] : [fits, MISSING],
    missing: name ? [explain, summary, fits] : [fits, SCORES],
  };
  return (fitting[intent] ?? [fits, MISSING, SCORES])
    .filter((question): question is string => Boolean(question))
    .filter((question) => !asked.includes(question.toLowerCase()))
    .slice(0, MOST);
}
