import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { request } from "@/api/client";
import type { components } from "@/api/schema";

export type Candidate = components["schemas"]["CandidateDetail"];
export type CandidateSummary = components["schemas"]["CandidateSummary"];
export type CandidateUpdate = components["schemas"]["CandidateUpdate"];
export type Evidence = components["schemas"]["Evidence"];
export type Work = components["schemas"]["WorkResponse"];
type CandidateList = components["schemas"]["CandidateList"];

export const PAGE_SIZE = 25;

export function useCandidates(page = 0) {
  return useQuery({
    queryKey: ["candidates", "list", page],
    queryFn: () =>
      request<CandidateList>("GET", `/candidates?limit=${PAGE_SIZE}&offset=${page * PAGE_SIZE}`),
  });
}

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
