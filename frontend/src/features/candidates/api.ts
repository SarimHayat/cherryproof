import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { PAGE_SIZE, request } from "@/api/client";
import type { components } from "@/api/schema";

export type Candidate = components["schemas"]["CandidateDetail"];
export type CandidateSummary = components["schemas"]["CandidateSummary"];
export type CandidateUpdate = components["schemas"]["CandidateUpdate"];
export type Work = components["schemas"]["WorkResponse"];
type CandidateList = components["schemas"]["CandidateList"];
type SkillCount = components["schemas"]["SkillCount"];

/** `filters` are extra query parameters. See filters.ts. */
export function useCandidates(page = 0, filters = "") {
  const query = `limit=${PAGE_SIZE}&offset=${page * PAGE_SIZE}${filters && `&${filters}`}`;
  return useQuery({
    queryKey: ["candidates", "list", query],
    queryFn: () => request<CandidateList>("GET", `/candidates?${query}`),
    placeholderData: keepPreviousData,
  });
}

export const useCandidateSkills = () =>
  useQuery({
    queryKey: ["candidates", "list", "skills"],
    queryFn: () => request<SkillCount[]>("GET", "/candidates/skills"),
  });

export function useCandidate(id: string) {
  return useQuery({
    queryKey: ["candidates", "one", id],
    queryFn: () => request<Candidate>("GET", `/candidates/${encodeURIComponent(id)}`),
  });
}

export function useEditCandidate(id: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (changes: CandidateUpdate) =>
      request<Candidate>("PATCH", `/candidates/${id}`, changes),
    onSuccess: (candidate) => {
      queryClient.setQueryData(["candidates", "one", id], candidate);
      return queryClient.invalidateQueries({ queryKey: ["candidates", "list"] });
    },
  });
}

/** Says that a detail was read correctly: the id of an entry, or the name of a contact detail. */
export function useConfirmDetail(id: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (entry: string) =>
      request<Candidate>("POST", `/candidates/${id}/confirm`, { entry }),
    onSuccess: (candidate) => queryClient.setQueryData(["candidates", "one", id], candidate),
  });
}

export function useDeleteCandidate(id: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => request<void>("DELETE", `/candidates/${id}`),
    onSuccess: () => {
      queryClient.removeQueries({ queryKey: ["candidates", "one", id] });
      void queryClient.invalidateQueries({ queryKey: ["resumes"] });
      return queryClient.invalidateQueries({ queryKey: ["candidates", "list"] });
    },
  });
}
