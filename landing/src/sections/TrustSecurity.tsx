import { Database, Lock, ShieldCheck } from "lucide-react";

import { useI18n } from "../lib/i18n";

const ICONS = [Database, Lock, ShieldCheck];

export default function TrustSecurity() {
  const { content } = useI18n();
  return (
    <section aria-labelledby="trust-title" className="border-y border-line bg-surface py-16 lg:py-24">
      <div className="mx-auto grid max-w-6xl gap-10 px-5 sm:px-6 lg:grid-cols-[0.34fr_0.66fr] lg:gap-14">
        <div>
          <p className="font-mono text-[11px] text-ink-muted">TRUST / SECURITY</p>
          <h2 id="trust-title" className="mt-3 text-3xl font-bold tracking-[-0.03em] text-ink md:text-4xl">
            {content.trust.title}
          </h2>
        </div>
        <ol className="border-t border-line">
          {content.trust.points.map((point, index) => {
            const Icon = ICONS[index % ICONS.length];
            return (
              <li
                key={point.title}
                className="grid gap-3 border-b border-line py-6 md:grid-cols-[auto_minmax(0,0.72fr)_minmax(0,1.28fr)] md:items-start md:gap-5"
              >
                <span className="flex items-center gap-3 md:flex-col md:items-start">
                  <span className="font-mono text-[11px] text-ink-muted">0{index + 1}</span>
                  <Icon aria-hidden="true" className="h-5 w-5 text-ink" strokeWidth={1.75} />
                </span>
                <h3 className="font-display text-lg font-semibold leading-snug text-ink">{point.title}</h3>
                <p className="text-sm leading-relaxed text-ink-muted">{point.body}</p>
              </li>
            );
          })}
        </ol>
      </div>
    </section>
  );
}
