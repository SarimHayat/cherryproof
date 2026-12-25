import { ChartColumn, CircleHelp, CircleMinus, type LucideIcon, Users } from "lucide-react";
import { MISSING, SCORES } from "./next";

interface StartersProps {
  /** Undefined while they load, so that no question changes under the mouse. */
  skills?: string[];
  job?: string;
  onAsk: (question: string) => void;
}

/** One ready question of each kind, about the recruiter's own skills and jobs. */
export function Starters({ skills, job, onAsk }: StartersProps) {
  const [first, second] = skills?.length ? skills : ["Python", "SQL"];
  const questions: [LucideIcon, string, string][] = [
    [Users, "Find people", `Who knows ${second ? `${first} and ${second}` : first}?`],
    [ChartColumn, "Best fit", `Who fits best for ${job ?? "a job"}?`],
    [CircleMinus, "What is missing", MISSING],
    [CircleHelp, "Scores", SCORES],
  ];
  return (
    <section aria-labelledby="starters">
      <h2 id="starters" className="sr-only">
        Ready questions
      </h2>
      <ul className="grid gap-3 sm:grid-cols-2">
        {questions.map(([Icon, title, question]) => (
          <li key={title}>
            <button
              type="button"
              disabled={!skills}
              onClick={() => onAsk(question)}
              className="sheet hover:border-action/60 hover:bg-panel flex h-full w-full flex-col items-start p-5 text-left transition-colors max-sm:py-4 compact:px-4.5 compact:py-4"
            >
              <Icon aria-hidden strokeWidth={1.75} className="text-action mb-2.5 size-6.5" />
              <span className="font-semibold">{title}</span>{" "}
              <span
                className={`text-muted wrap-anywhere transition-opacity ${skills ? "" : "opacity-0"}`}
              >
                {question}
              </span>
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}
