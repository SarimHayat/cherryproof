import { longMoment } from "@/features/hiring/stages";

/** The words between brackets that are replaced by the details of one candidate. */
export const WORDS = ["[Name]", "[Job]", "[Interview time]", "[My name]"] as const;

export interface Details {
  name: string | null;
  job: string;
  interviewAt: string | null;
  me: string;
}

const BRACKETS = /( ?)(\[[^[\]\n]{1,40}\])/g;

/** Puts the details in the text. What is not known stays between brackets, for the reader to see. */
export function fillIn(text: string, { name, job, interviewAt, me }: Details): string {
  const values = new Map([
    ["[name]", name],
    ["[job]", job],
    ["[interview time]", interviewAt && longMoment(interviewAt).replace(",", " at")],
    ["[my name]", me],
  ]);
  return text.replace(BRACKETS, (all, space: string, word: string) => {
    const value = values.get(word.toLowerCase());
    if (value) return space + value;
    // Without a name, "Hello [Name]," is simply "Hello,".
    return space && word.toLowerCase() === "[name]" ? "" : all;
  });
}

/** Everything between brackets, once each. */
export const inBrackets = (text: string) => [
  ...new Set([...text.matchAll(BRACKETS)].map(([, , word]) => word!)),
];

export const unknownWords = (text: string) =>
  inBrackets(text).filter((word) => !WORDS.some((known) => known.toLowerCase() === word.toLowerCase()));
