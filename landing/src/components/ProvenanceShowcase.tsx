import type { ReactNode } from "react";

export default function ProvenanceShowcase({
  title,
  body,
  callouts,
}: {
  title: string;
  body: string;
  callouts: string[];
  children?: ReactNode;
}) {
  return (
    <div className="grid gap-6 rounded-card border border-line bg-surface p-6 lg:grid-cols-[1.15fr_0.85fr]">
      <div>
        <img
          src="/screenshots/dashboard/en/light/inbox-1280.png"
          alt="Dashboard inbox showing a bot answer with its Answer provenance panel open"
          width={1280}
          height={900}
          loading="lazy"
          className="h-auto w-full rounded-card border border-line"
        />
      </div>
      <div className="flex flex-col justify-center gap-4">
        <h3 className="text-xl font-semibold text-ink">{title}</h3>
        <p className="text-sm leading-relaxed text-ink-muted">{body}</p>
        <ol className="space-y-3">
          {callouts.map((callout, index) => (
            <li key={callout} className="flex gap-3 text-sm text-ink">
              <span className="nums flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-primary text-xs font-bold text-primary-ink">
                {index + 1}
              </span>
              <span>{callout}</span>
            </li>
          ))}
        </ol>
      </div>
    </div>
  );
}
