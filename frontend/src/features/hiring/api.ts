import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { request } from "@/api/client";
import { download } from "@/api/download";
import type { components } from "@/api/schema";

type Board = components["schemas"]["HiringBoard"];
type HiringChange = components["schemas"]["HiringChange"];
export type HiringPerson = components["schemas"]["HiringPerson"];
export type AgendaPerson = components["schemas"]["AgendaPerson"];
export type HiringDetail = components["schemas"]["HiringDetail"];
export type HiringEntry = components["schemas"]["HiringEntryResponse"];
export type Stage = components["schemas"]["HiringStage"];
export type FileKind = components["schemas"]["FileKind"];

// Under "matches", because a new decision or score changes the board as well.
const all = (jobId: string) => ["matches", "hiring", jobId];
const boardKey = (jobId: string) => [...all(jobId), "board"];
const personKey = (jobId: string, candidateId: string) => [...all(jobId), "one", candidateId];

const path = (jobId: string, candidateId = "") =>
  `/jobs/${encodeURIComponent(jobId)}/hiring${candidateId && `/${encodeURIComponent(candidateId)}`}`;

export const useBoard = (jobId: string) =>
  useQuery({
    queryKey: boardKey(jobId),
    queryFn: () => request<Board>("GET", path(jobId)),
    staleTime: 0,
  });

/** The people on any board who need attention: an interview, or no news for days. */
export const useAgenda = () =>
  useQuery({
    queryKey: ["matches", "agenda"],
    queryFn: () => request<components["schemas"]["Agenda"]>("GET", "/agenda"),
    staleTime: 0,
  });

export const useHiringPerson = (jobId: string, candidateId: string) =>
  useQuery({
    queryKey: personKey(jobId, candidateId),
    queryFn: () => request<HiringDetail>("GET", path(jobId, candidateId)),
    staleTime: 0,
  });

/** Moves someone or changes their interview date. It shows at once, and is undone if it fails. */
export function useChangeProgress(jobId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ candidateId, ...change }: HiringChange & { candidateId: string }) =>
      request<void>("PATCH", path(jobId, candidateId), change),
    onMutate: async ({ candidateId, ...change }) => {
      await queryClient.cancelQueries({ queryKey: all(jobId) });
      const now = new Date().toISOString();
      const apply = <T extends HiringPerson>(person: T): T => ({
        ...person,
        ...change,
        ...(change.stage && { since: now, last_activity: now }),
      });
      queryClient.setQueryData<Board>(boardKey(jobId), (board) =>
        board && {
          people: board.people.map((person) =>
            person.candidate_id === candidateId ? apply(person) : person,
          ),
        },
      );
      queryClient.setQueryData<HiringDetail>(
        personKey(jobId, candidateId),
        (person) => person && apply(person),
      );
    },
    onSettled: () => queryClient.invalidateQueries({ queryKey: all(jobId) }),
  });
}

export function useAddNote(jobId: string, candidateId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (text: string) =>
      request<HiringEntry>("POST", `${path(jobId, candidateId)}/notes`, { text }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: all(jobId) }),
  });
}

export function useDeleteNote(jobId: string, candidateId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (noteId: string) =>
      request<void>("DELETE", `${path(jobId, candidateId)}/notes/${noteId}`),
    onSettled: () => queryClient.invalidateQueries({ queryKey: all(jobId) }),
  });
}

export interface ShareChoice {
  kind: FileKind;
  contact: boolean;
  notes: boolean;
}

/** Saves the shortlist as a file. Interview times are written the way this device shows them. */
export function useShareShortlist(job: { id: string; title: string }) {
  return useMutation({
    mutationFn: ({ kind, contact, notes }: ShareChoice) => {
      const wanted = new URLSearchParams({
        kind,
        contact: String(contact),
        notes: String(notes),
        time_zone: Intl.DateTimeFormat().resolvedOptions().timeZone,
      });
      const ending = kind === "pdf" ? "pdf" : "xlsx";
      return download(`${path(job.id)}/file?${wanted}`, `Shortlist for ${job.title}.${ending}`);
    },
  });
}
