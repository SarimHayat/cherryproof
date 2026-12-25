const BULLET = /^\s*([•●▪◦‣*–-])\s+(.+)$/;

/** Text with line breaks. A long line with a bullet goes on under its own words. */
export function Lines({ text, className = "" }: { text: string; className?: string }) {
  return (
    <div className={`whitespace-pre-line wrap-anywhere ${className}`}>
      {text.split("\n").map((line, index) => {
        const [, bullet, words] = BULLET.exec(line) ?? [];
        return bullet ? (
          <p key={index} className="flex">
            <span className="w-4 shrink-0">{bullet} </span>
            <span className="min-w-0">{words}</span>
          </p>
        ) : (
          <p key={index} className="min-h-[1lh]">
            {line}
          </p>
        );
      })}
    </div>
  );
}
