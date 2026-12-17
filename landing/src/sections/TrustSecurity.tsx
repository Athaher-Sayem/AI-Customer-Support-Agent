import { Database, Lock, ShieldCheck } from "lucide-react";

import { useI18n } from "../lib/i18n";

const ICONS = [Database, Lock, ShieldCheck];

export default function TrustSecurity() {
  const { content } = useI18n();
  return (
    <section aria-labelledby="trust-title" className="bg-surface py-14">
      <div className="mx-auto max-w-6xl px-4">
        <h2 id="trust-title" className="text-3xl font-bold text-ink">
          {content.trust.title}
        </h2>
        <div className="mt-8 grid gap-6 md:grid-cols-3">
          {content.trust.points.map((point, index) => {
            const Icon = ICONS[index % ICONS.length];
            return (
              <div key={point.title} className="border-l-2 border-primary pl-4">
                <Icon aria-hidden="true" className="h-6 w-6 text-primary" strokeWidth={1.75} />
                <h3 className="mt-3 text-xl font-semibold text-ink">{point.title}</h3>
                <p className="mt-2 text-sm leading-relaxed text-ink-muted">{point.body}</p>
              </div>
            );
          })}
        </div>
      </div>
    </section>
  );
}
