import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { request } from "@/api/client";
import type { components } from "@/api/schema";

export type CandidateJob = components["schemas"]["CandidateJob"];
type ApplicantsAdd = components["schemas"]["ApplicantsAdd"];
type ApplicantsAdded = components["schemas"]["ApplicantsAdded"];

export const useCandidateJobs = (candidateId: string) =>
  useQuery({
    queryKey: ["matches", "candidate", candidateId],
    queryFn: () => request<CandidateJob[]>("GET", `/candidates/${candidateId}/matches`),
    staleTime: 0,
  });

/** Who applied is shown on job pages, in the ranking, on profiles and in the candidate filter. */
function useRefresh() {
  const queryClient = useQueryClient();
  return () =>
    Promise.all(
      [["matches"], ["jobs", "one"], ["candidates", "list"]].map((queryKey) =>
        queryClient.invalidateQueries({ queryKey }),
      ),
    );
}

export function useAddApplicants() {
  const refresh = useRefresh();
  return useMutation({
    mutationFn: ({ jobId, ...data }: ApplicantsAdd & { jobId: string }) =>
      request<ApplicantsAdded>("POST", `/jobs/${jobId}/applicants`, data),
    onSuccess: refresh,
  });
}

export function useRemoveApplicant(candidateId: string) {
  const refresh = useRefresh();
  return useMutation({
    mutationFn: (jobId: string) =>
      request<void>("DELETE", `/jobs/${jobId}/applicants/${candidateId}`),
    onSuccess: refresh,
  });
}
