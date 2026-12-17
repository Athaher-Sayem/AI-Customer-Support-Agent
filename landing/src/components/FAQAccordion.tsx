import { useId, useState } from "react";

import { FAQ_BN, FAQ_EN } from "../content/faq";
import { useI18n } from "../lib/i18n";

export default function FAQAccordion() {
  const { lang, content } = useI18n();
  const items = lang === "bn" ? FAQ_BN : FAQ_EN;
  const [open, setOpen] = useState<number | null>(0);
  const baseId = useId();
  return (
    <section id="faq" aria-labelledby="faq-title" className="mx-auto max-w-3xl px-4 py-12">
      <h2 id="faq-title" className="text-3xl font-bold text-ink">
        {content.faq.title}
      </h2>
      <p className="mt-2 text-md text-ink-muted">{content.faq.sub}</p>
      <div className="mt-6 divide-y divide-line rounded-card border border-line bg-surface">
        {items.map((item, index) => {
          const expanded = open === index;
          const panelId = `${baseId}-panel-${index}`;
          const buttonId = `${baseId}-button-${index}`;
          return (
            <div key={item.question}>
              <h3>
                <button
                  id={buttonId}
                  type="button"
                  aria-expanded={expanded}
                  aria-controls={panelId}
                  onClick={() => setOpen(expanded ? null : index)}
                  className="flex min-h-11 w-full items-center justify-between gap-4 px-4 py-3 text-left text-base font-semibold text-ink hover:bg-primary-soft focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary"
                >
                  <span>{item.question}</span>
                  <span aria-hidden="true" className="text-lg text-ink-muted">
                    {expanded ? "−" : "+"}
                  </span>
                </button>
              </h3>
              <div
                id={panelId}
                role="region"
                aria-labelledby={buttonId}
                hidden={!expanded}
                className="px-4 pb-4 text-sm leading-relaxed text-ink-muted"
              >
                {item.answer}
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
}
