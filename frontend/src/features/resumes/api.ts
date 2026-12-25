import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { request, requestFile } from "@/api/client";
import { download } from "@/api/download";
import type { components } from "@/api/schema";

export type Resume = components["schemas"]["ResumeResponse"];
export type ResumeDetail = components["schemas"]["ResumeDetail"];
export type UploadResult = components["schemas"]["UploadResult"];
type ResumeList = components["schemas"]["ResumeList"];

// Matches the server's limits. The server checks again.
export const MAX_FILES = 20;

export const isWaiting = (resume: Resume) =>
  resume.status === "uploaded" || resume.status === "processing";

export function useResumes() {
  return useQuery({
    queryKey: ["resumes"],
    queryFn: () => request<ResumeList>("GET", "/resumes"),
    // Keep checking while something is being read, then stop.
    refetchInterval: (query) => (query.state.data?.items.some(isWaiting) ? 1500 : false),
  });
}

/** Loads nothing while there is no id. */
export const useResume = (id: string | undefined) =>
  useQuery({
    queryKey: ["resumes", id],
    queryFn: () => request<ResumeDetail>("GET", `/resumes/${encodeURIComponent(id!)}`),
    enabled: id !== undefined,
  });

export const usePagePicture = (id: string, page: number) =>
  useQuery({
    queryKey: ["resumes", id, "page", page],
    queryFn: () => requestFile(`/resumes/${id}/pages/${page}`),
    staleTime: Number.POSITIVE_INFINITY,
    gcTime: 0, // do not keep pictures of private documents after leaving the page
  });

export function useUpload() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (files: File[]) => {
      const form = new FormData();
      for (const file of files) form.append("files", file);
      return request<UploadResult[]>("POST", "/resumes", form);
    },
    onSettled: () => queryClient.invalidateQueries({ queryKey: ["resumes"] }),
  });
}

export function useRetryResume() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => request<Resume>("POST", `/resumes/${id}/reprocess`),
    onSettled: () => queryClient.invalidateQueries({ queryKey: ["resumes"] }),
  });
}

export function useDeleteResume() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => request<void>("DELETE", `/resumes/${id}`),
    onSettled: () => queryClient.invalidateQueries({ queryKey: ["resumes"] }),
  });
}

export const downloadResume = (resume: Resume) =>
  download(`/resumes/${resume.id}/file`, resume.original_filename);
