import { ArrowUp, LoaderCircle } from "lucide-react";
import { type FormEvent, type Ref, useState } from "react";

interface QuestionBoxProps {
  ref: Ref<HTMLInputElement>;
  busy: boolean;
  onAsk: (question: string) => void;
}

/** The field and its button in one round frame. The next question can be typed during an answer. */
export function QuestionBox({ ref, busy, onAsk }: QuestionBoxProps) {
  const [question, setQuestion] = useState("");

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!question.trim() || busy) return;
    onAsk(question.trim());
    setQuestion("");
  }

  return (
    <form
      onSubmit={submit}
      className="border-field-line bg-field has-[input:focus-visible]:outline-action flex items-center gap-2 rounded-full border p-1.5 pl-5 has-[input:focus-visible]:outline-2 has-[input:focus-visible]:outline-offset-2"
    >
      <input
        ref={ref}
        aria-label="Your question"
        placeholder="Ask about your candidates and jobs"
        value={question}
        maxLength={500}
        autoComplete="off"
        enterKeyHint="send"
        onChange={(event) => setQuestion(event.target.value)}
        className="placeholder:text-muted min-h-11 min-w-0 grow bg-transparent outline-none"
      />
      <button
        type="submit"
        aria-label="Ask"
        title="Ask"
        disabled={busy}
        aria-busy={busy || undefined}
        className="round-button polished bg-action text-on-action enabled:hover:bg-action-hover disabled:opacity-60"
      >
        {busy ? (
          <LoaderCircle aria-hidden className="size-5 motion-safe:animate-spin" />
        ) : (
          <ArrowUp aria-hidden className="size-5" />
        )}
      </button>
    </form>
  );
}
