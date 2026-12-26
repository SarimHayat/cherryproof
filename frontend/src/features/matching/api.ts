import {
  keepPreviousData,
  queryOptions,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import { useEffect } from "react";
import { PAGE_SIZE, request } from "@/api/client";
import type { components } from "@/api/schema";

export type MatchDetail = components["schemas"]["MatchDetail"];
export type MatchList = components["schemas"]["MatchList"];
export type MatchSummary = components["schemas"]["MatchSummary"];
export type Comparison = components["schemas"]["Comparison"];
export type Weights = components["schemas"]["ScoringWeights"];
export type Decision = components["schemas"]["Decision"];
export type ComponentName = components["schemas"]["ComponentName"];
type ScoringSettings = components["schemas"]["ScoringSettingsResponse"];

export const COMPONENTS: Record<ComponentName, { label: string; about: string }> = {
  skills: {
    label: "Skills",
    about: "The share of requested skills the resume shows. Required skills count for more.",
  },
  semantic: {
    label: "Meaning",
    about: "How close the resume's wording is in meaning to each thing the job asks for.",
  },
  experience: {
    label: "Relevant experience",
    about: "Years in relevant jobs, compared with the years asked for. They count as far as the skills match.",
  },
  tfidf: {
    label: "Shared words",
    about: "How many distinctive words both texts share. A simple method to compare against.",
  },
};
export const COMPONENT_NAMES = Object.keys(COMPONENTS) as ComponentName[];

export interface MatchFilters {
  /** "none" shows the people the recruiter has not decided about. */
  decision: Decision | "none" | "";
  text: string;
  applicantsOnly: boolean;
}

function path(jobId: string, page: number, { decision, text, applicantsOnly }: MatchFilters) {
  const query = new URLSearchParams({
    limit: String(PAGE_SIZE),
    offset: String(page * PAGE_SIZE),
    applicants_only: String(applicantsOnly),
  });
  if (decision) query.set("decision", decision);
  if (text) query.set("q", text);
  return `/jobs/${encodeURIComponent(jobId)}/matches?${query}`;
}

// Always asks again when a page opens: editing a job or candidate makes scores out of date.
export const useMatches = (jobId: string, page: number, filters: MatchFilters) =>
  useQuery({
    queryKey: ["matches", "job", jobId, page, filters],
    queryFn: () => request<MatchList>("GET", path(jobId, page, filters)),
    staleTime: 0,
    placeholderData: keepPreviousData,
  });

export const useComparison = (jobId: string, candidateIds: string[]) =>
  useQuery({
    queryKey: ["matches", "comparison", jobId, ...candidateIds],
    queryFn: () => {
      const query = new URLSearchParams(candidateIds.map((id) => ["candidate", id]));
      return request<Comparison>("GET", `/jobs/${encodeURIComponent(jobId)}/comparison?${query}`);
    },
    enabled: jobId !== "" && candidateIds.length > 1,
    staleTime: 0,
  });

const oneMatch = (id: string) =>
  queryOptions({
    queryKey: ["matches", "one", id],
    queryFn: () => request<MatchDetail>("GET", `/matches/${encodeURIComponent(id)}`),
    staleTime: 0,
  });

export const useMatch = (id: string) => useQuery(oneMatch(id));

/** Loads someone who will probably be opened next, so that they show at once. */
export function usePrepareMatch(id: string | undefined) {
  const queryClient = useQueryClient();
  useEffect(() => {
    // What is already there is good enough: opening the person asks for the newest anyway.
    if (id) void queryClient.prefetchQuery({ ...oneMatch(id), staleTime: Infinity });
  }, [id, queryClient]);
}

/** Null takes a decision back. The new state is shown once every list has it. */
export function useDecide(jobId: string, candidateId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (decision: Decision | null) =>
      request<void>("PUT", `/jobs/${jobId}/decisions/${candidateId}`, { decision }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["matches"] }),
  });
}

/** The same decision for several people. Either everyone gets it, or nobody. */
export function useDecideTogether(jobId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (change: components["schemas"]["DecisionsChange"]) =>
      request<components["schemas"]["DecisionsChanged"]>("PUT", `/jobs/${jobId}/decisions`, change),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["matches"] }),
  });
}

export function useRunMatching(jobId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => request<MatchList>("POST", `/jobs/${encodeURIComponent(jobId)}/matches?limit=${PAGE_SIZE}`),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["matches"] }),
  });
}

export const useScoring = () =>
  useQuery({
    queryKey: ["scoring"],
    queryFn: () => request<ScoringSettings>("GET", "/settings/scoring"),
  });

export function useChangeScoring() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (weights: Weights) => request<ScoringSettings>("PUT", "/settings/scoring", weights),
    onSuccess: (settings) => {
      queryClient.setQueryData(["scoring"], settings);
      return queryClient.invalidateQueries({ queryKey: ["matches"] });
    },
  });
}
