import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { request } from "@/api/client";
import type { components } from "@/api/schema";

type MessageList = components["schemas"]["MessageList"];
export type MessageKind = components["schemas"]["MessageKind"];
export type Message = components["schemas"]["MessageResponse"];
export type Wording = components["schemas"]["MessageWording"];

const KEY = ["messages"];

export const useMessages = () =>
  useQuery({
    queryKey: KEY,
    queryFn: () => request<MessageList>("GET", "/settings/messages"),
  });

export function useSaveMessage() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ kind, subject, body }: Wording & { kind: MessageKind }) =>
      request<Message>("PUT", `/settings/messages/${kind}`, { subject, body }),
    onSuccess: (saved) =>
      queryClient.setQueryData<MessageList>(
        KEY,
        (list) =>
          list && {
            messages: list.messages.map((message) => (message.kind === saved.kind ? saved : message)),
          },
      ),
  });
}
