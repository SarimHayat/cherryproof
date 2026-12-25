import type { UseMutationResult } from "@tanstack/react-query";
import { createContext } from "react";

/** How a page answers "Check this": where to correct a detail, and how to say that it is right. */
export interface Checking {
  source: "resume" | "job description";
  editTo: string;
  /** Takes the id of an entry, or the name of a contact detail. */
  confirm: Pick<
    UseMutationResult<unknown, Error, string>,
    "mutate" | "reset" | "isPending" | "error"
  >;
}

export const CheckingContext = createContext<Checking | null>(null);
