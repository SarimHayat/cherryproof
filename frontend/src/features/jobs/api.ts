import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { PAGE_SIZE, request } from "@/api/client";
import type { components } from "@/api/schema";

export type Job = components["schemas"]["JobDetail"];
export type JobSummary = components["schemas"]["JobSummary"];
export type JobStatus = components["schemas"]["JobStatus"];
export type Requirement = components["schemas"]["RequirementResponse"];
export type RequirementInput = components["schemas"]["RequirementInput"];
type JobList = components["schemas"]["JobList"];
type JobCreate = components["schemas"]["JobCreate"];
type JobUpdate = components["schemas"]["JobUpdate"];

export const STATUS_LABELS: Record<JobStatus, string> = {
  draft: "Draft",
  open: "Open",
  closed: "Closed",
};

export function useJobs(page = 0) {
  return useQuery({
    queryKey: ["jobs", "list", page],
    queryFn: () => request<JobList>("GET", `/jobs?limit=${PAGE_SIZE}&offset=${page * PAGE_SIZE}`),
  });
}

/** For choosing a job from a list: the newest 100. */
export const useJobOptions = () =>
  useQuery({
    queryKey: ["jobs", "list", "options"],
    queryFn: () => request<JobList>("GET", "/jobs?limit=100"),
  });

export function useJob(id: string) {
  return useQuery({
    queryKey: ["jobs", "one", id],
    queryFn: () => request<Job>("GET", `/jobs/${encodeURIComponent(id)}`),
  });
}

/** Every change answers with the whole job, so the page can show it without asking again. */
function useJobChange<T>(send: (data: T) => Promise<Job>) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: send,
    onSuccess: (job) => {
      queryClient.setQueryData(["jobs", "one", job.id], job);
      return queryClient.invalidateQueries({ queryKey: ["jobs", "list"] });
    },
  });
}

export const useCreateJob = () =>
  useJobChange((data: JobCreate) => request<Job>("POST", "/jobs", data));

export const useEditJob = (id: string) =>
  useJobChange((data: JobUpdate) => request<Job>("PATCH", `/jobs/${id}`, data));

export const useAnalyzeJob = (id: string) =>
  useJobChange<void>(() => request<Job>("POST", `/jobs/${id}/analyze`));

export const useEditRequirements = (id: string) =>
  useJobChange((requirements: RequirementInput[]) =>
    request<Job>("PUT", `/jobs/${id}/requirements`, { requirements }),
  );

/** Says that a requirement was read correctly. */
export const useConfirmRequirement = (id: string) =>
  useJobChange((requirementId: string) =>
    request<Job>("POST", `/jobs/${id}/requirements/${requirementId}/confirm`),
  );

export function useDeleteJob(id: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: () => request<void>("DELETE", `/jobs/${id}`),
    onSuccess: () => {
      queryClient.removeQueries({ queryKey: ["jobs", "one", id] });
      return queryClient.invalidateQueries({ queryKey: ["jobs", "list"] });
    },
  });
}
