import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { request } from "@/api/client";
import type { components } from "@/api/schema";

export type Answer = components["schemas"]["Answer"];
export type AnswerRecord = components["schemas"]["Record"];
export type Choice = components["schemas"]["Choice"];

/** What the conversation is about. The API remembers nothing, so it is sent every time. */
interface About {
  job_id: string | null;
  candidate_ids: string[];
}

export interface Turn {
  id: number;
  question: string;
  about: About;
  chosen: string[];
  answer?: Answer;
  error?: string;
}

const KEY = ["assistant"];
const NOTHING_YET: Turn[] = [];

/**
 * The conversation lives in memory only. It survives opening a candidate and coming back, and is
 * gone after a reload or signing out.
 */
export function useConversation() {
  const queryClient = useQueryClient();
  const { data: turns } = useQuery({
    queryKey: KEY,
    queryFn: () => NOTHING_YET,
    initialData: NOTHING_YET,
    staleTime: Infinity,
    gcTime: Infinity,
  });
  const change = (update: (turns: Turn[]) => Turn[]) =>
    queryClient.setQueryData<Turn[]>(KEY, (now) => update(now ?? NOTHING_YET));

  const asking = useMutation({
    mutationFn: ({ question, about }: Turn) =>
      request<Answer>("POST", "/assistant/query", { question, ...about }),
    onMutate: (turn) => {
      change((now) => [...now, turn]);
    },
    onSuccess: (answer, turn) => {
      change((now) => now.map((other) => (other.id === turn.id ? { ...other, answer } : other)));
    },
    onError: (error, turn) => {
      change((now) =>
        now.map((other) => (other.id === turn.id ? { ...other, error: error.message } : other)),
      );
    },
  });

  function send(question: string, about: About, chosen: string[] = []) {
    const id = Math.max(0, ...turns.map((turn) => turn.id)) + 1;
    asking.mutate({ id, question, about, chosen });
  }

  function ask(question: string) {
    const last = turns.findLast((turn) => turn.answer)?.answer;
    send(question, { job_id: last?.job_id ?? null, candidate_ids: last?.candidate_ids ?? [] });
  }

  /** Asks the same question again, now with the answer to "which one do you mean?". */
  function choose({ question, about, chosen }: Turn, choice: Choice) {
    if (choice.candidate_id) {
      // Only the people chosen for this question. Two names in one question can both be unclear.
      const people = [...chosen, choice.candidate_id];
      send(question, { ...about, candidate_ids: people }, people);
    } else {
      send(question, { ...about, job_id: choice.job_id ?? null }, chosen);
    }
  }

  return { turns, ask, choose, busy: asking.isPending, startAgain: () => change(() => NOTHING_YET) };
}
