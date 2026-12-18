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
    <div className="grid items-center gap-10 lg:grid-cols-[1.12fr_0.88fr] lg:gap-14">
      <div className="relative">
        <div
          aria-hidden="true"
          className="absolute -bottom-3 -left-3 -right-3 -top-3 -z-10 rounded-overlay border border-line bg-sunken sm:-bottom-4 sm:-left-4 sm:-right-4 sm:-top-4"
        />
        <img
          src="/screenshots/dashboard/en/light/inbox-1280.png"
          alt="Dashboard inbox showing a bot answer with its Answer provenance panel open"
          width={1280}
          height={900}
          loading="lazy"
          className="h-auto w-full rounded-card border border-line"
        />
      </div>
      <div>
        <p className="font-mono text-[11px] text-ink-muted">01 / PROVENANCE</p>
        <h3 className="mt-3 text-2xl font-bold tracking-[-0.025em] text-ink md:text-3xl">{title}</h3>
        <p className="mt-4 text-base leading-relaxed text-ink-muted">{body}</p>
        <ol className="mt-7 border-t border-line">
          {callouts.map((callout, index) => (
            <li key={callout} className="flex gap-4 border-b border-line py-4 text-sm leading-relaxed text-ink">
              <span className="nums shrink-0 font-mono text-[11px] text-ink-muted">0{index + 1}</span>
              <span>{callout}</span>
            </li>
          ))}
        </ol>
      </div>
    </div>
  );
}
