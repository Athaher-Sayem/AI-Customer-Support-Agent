import { useId, useState } from "react";

import { FAQ_BN, FAQ_EN } from "../content/faq";
import { useI18n } from "../lib/i18n";

export default function FAQAccordion() {
  const { lang, content } = useI18n();
  const items = lang === "bn" ? FAQ_BN : FAQ_EN;
  const [open, setOpen] = useState<number | null>(0);
  const baseId = useId();
  return (
    <section id="faq" aria-labelledby="faq-title" className="mx-auto max-w-6xl px-5 py-16 sm:px-6 lg:py-24">
      <div className="grid gap-10 lg:grid-cols-[0.38fr_0.62fr] lg:gap-14">
        <div className="lg:sticky lg:top-24 lg:self-start">
          <p className="font-mono text-[11px] text-ink-muted">FAQ</p>
          <h2 id="faq-title" className="mt-3 text-3xl font-bold tracking-[-0.03em] text-ink md:text-4xl">
            {content.faq.title}
          </h2>
          <p className="mt-4 max-w-sm text-base leading-relaxed text-ink-muted">{content.faq.sub}</p>
        </div>
        <div className="border-t border-line">
          {items.map((item, index) => {
            const expanded = open === index;
            const panelId = `${baseId}-panel-${index}`;
            const buttonId = `${baseId}-button-${index}`;
            return (
              <div key={item.question} className="border-b border-line">
                <h3>
                  <button
                    id={buttonId}
                    type="button"
                    aria-expanded={expanded}
                    aria-controls={panelId}
                    onClick={() => setOpen(expanded ? null : index)}
                    className="flex min-h-12 w-full items-start justify-between gap-5 py-4 text-left transition-colors duration-fast hover:text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
                  >
                    <span className="flex min-w-0 items-baseline gap-3">
                      <span aria-hidden="true" className="nums shrink-0 font-mono text-[11px] text-ink-muted">
                        {String(index + 1).padStart(2, "0")}
                      </span>
                      <span className="font-display text-base font-semibold leading-snug text-ink sm:text-lg">
                        {item.question}
                      </span>
                    </span>
                    <span
                      aria-hidden="true"
                      className={`mt-1 flex h-6 w-6 shrink-0 items-center justify-center rounded-control border border-line-strong font-mono text-sm leading-none transition-[transform,background-color] duration-fast ${
                        expanded ? "rotate-45 bg-ink text-canvas" : "text-ink-muted"
                      }`}
                    >
                      +
                    </span>
                  </button>
                </h3>
                <div
                  id={panelId}
                  role="region"
                  aria-labelledby={buttonId}
                  hidden={!expanded}
                  className="pb-5 pl-8 pr-10 text-sm leading-relaxed text-ink-muted sm:text-base"
                >
                  {item.answer}
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </section>
  );
}
