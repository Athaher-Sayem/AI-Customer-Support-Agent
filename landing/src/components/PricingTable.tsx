import { useState } from "react";

import { PRICING_PLANS, formatBdt } from "../content/pricing";
import { useI18n } from "../lib/i18n";

export default function PricingTable() {
  const { content, lang } = useI18n();
  const [billing, setBilling] = useState<"monthly" | "yearly">("monthly");
  const t = content.pricing;
  return (
    <div className="overflow-hidden rounded-card border border-line bg-surface">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line px-5 py-4 sm:px-6">
        <div className="inline-flex rounded-control border border-line bg-sunken p-0.5">
          <button
            type="button"
            aria-pressed={billing === "monthly"}
            onClick={() => setBilling("monthly")}
            className={`min-h-10 rounded-xs px-4 text-sm font-medium transition-colors duration-fast ${
              billing === "monthly" ? "bg-surface text-ink shadow-elev1" : "text-ink-muted hover:text-ink"
            }`}
          >
            {t.monthly}
          </button>
          <button
            type="button"
            aria-pressed={billing === "yearly"}
            onClick={() => setBilling("yearly")}
            className={`min-h-10 rounded-xs px-4 text-sm font-medium transition-colors duration-fast ${
              billing === "yearly" ? "bg-surface text-ink shadow-elev1" : "text-ink-muted hover:text-ink"
            }`}
          >
            {t.yearly}
          </button>
        </div>
        {billing === "yearly" ? (
          <p role="status" className="font-mono text-[11px] font-medium text-success">
            {t.yearlyNote}
          </p>
        ) : (
          <p className="font-mono text-[11px] text-ink-muted">BDT · {t.perMonth}</p>
        )}
      </div>
      <div className="grid md:grid-cols-3">
        {PRICING_PLANS.map((plan) => {
          const price = billing === "monthly" ? plan.monthlyBdt : plan.yearlyBdt;
          return (
            <article
              key={plan.id}
              aria-labelledby={`plan-${plan.id}`}
              className={`relative flex flex-col p-6 sm:p-7 ${
                plan.featured ? "bg-canvas" : "bg-surface"
              } border-b border-line last:border-b-0 md:border-b-0 md:border-r md:last:border-r-0`}
            >
              {plan.featured ? (
                <span className="absolute inset-x-0 top-0 h-0.5 bg-accent" aria-hidden="true" />
              ) : null}
              <div className="flex min-h-8 items-center justify-between gap-2">
                <h3 id={`plan-${plan.id}`} className="font-display text-xl font-semibold tracking-tight text-ink">
                  {lang === "bn" ? plan.nameBn : plan.nameEn}
                </h3>
                {plan.featured ? (
                  <span className="rounded-xs bg-accent-soft px-2 py-1 font-mono text-[10px] font-medium text-accent-ink">
                    {lang === "bn" ? "সবচেয়ে জনপ্রিয়" : "Most popular"}
                  </span>
                ) : null}
              </div>
              <p className="mt-5 flex items-baseline gap-1.5 text-ink">
                <span className="nums font-display text-4xl font-bold leading-none tracking-[-0.04em]">
                  {formatBdt(price)}
                </span>
                <span className="text-sm text-ink-muted">{t.perMonth}</span>
              </p>
              <ul className="mt-6 flex-1 space-y-3 border-t border-line pt-5 text-sm text-ink-muted">
                {(lang === "bn" ? plan.featuresBn : plan.featuresEn).map((feature) => (
                  <li key={feature} className="flex gap-2.5">
                    <span aria-hidden="true" className="mt-0.5 font-mono text-xs text-success">
                      ✓
                    </span>
                    <span>{feature}</span>
                  </li>
                ))}
              </ul>
              <a
                href="#book-demo"
                className={`mt-7 inline-flex min-h-11 items-center justify-center rounded-control px-4 text-sm font-semibold transition-colors duration-fast ${
                  plan.featured
                    ? "bg-ink text-canvas hover:bg-primary"
                    : "border border-line-strong text-ink hover:border-ink-muted hover:bg-sunken"
                }`}
              >
                {t.cta}
              </a>
            </article>
          );
        })}
      </div>
    </div>
  );
}
