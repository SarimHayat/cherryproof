import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { request } from "@/api/client";
import type { components } from "@/api/schema";

export type Overview = components["schemas"]["Overview"];
export type MatchingOverview = components["schemas"]["MatchingOverview"];

// Always asks again when a page opens, because almost every other page can change these numbers.
export const useOverview = () =>
  useQuery({
    queryKey: ["analytics", "overview"],
    queryFn: () => request<Overview>("GET", "/analytics"),
    staleTime: 0,
  });

export const useMatchingOverview = (jobId: string) =>
  useQuery({
    queryKey: ["analytics", "matching", jobId],
    queryFn: () =>
      request<MatchingOverview>(
        "GET",
        `/analytics/matching${jobId && `?job_id=${encodeURIComponent(jobId)}`}`,
      ),
    staleTime: 0,
    placeholderData: keepPreviousData,
  });
