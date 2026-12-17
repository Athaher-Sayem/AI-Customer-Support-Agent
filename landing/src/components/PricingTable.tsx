import { useState } from "react";

import { PRICING_PLANS, formatBdt } from "../content/pricing";
import { useI18n } from "../lib/i18n";

export default function PricingTable() {
  const { content, lang } = useI18n();
  const [billing, setBilling] = useState<"monthly" | "yearly">("monthly");
  const t = content.pricing;
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-center gap-3">
        <button
          type="button"
          aria-pressed={billing === "monthly"}
          onClick={() => setBilling("monthly")}
          className={`min-h-11 rounded-full px-4 text-sm font-semibold ${
            billing === "monthly" ? "bg-primary text-primary-ink" : "border border-ink-muted text-ink"
          }`}
        >
          {t.monthly}
        </button>
        <button
          type="button"
          aria-pressed={billing === "yearly"}
          onClick={() => setBilling("yearly")}
          className={`min-h-11 rounded-full px-4 text-sm font-semibold ${
            billing === "yearly" ? "bg-primary text-primary-ink" : "border border-ink-muted text-ink"
          }`}
        >
          {t.yearly}
        </button>
      </div>
      {billing === "yearly" ? (
        <p role="status" className="text-center text-sm font-medium text-success">
          {t.yearlyNote}
        </p>
      ) : null}
      <div className="grid gap-4 md:grid-cols-3">
        {PRICING_PLANS.map((plan) => {
          const price = billing === "monthly" ? plan.monthlyBdt : plan.yearlyBdt;
          return (
            <article
              key={plan.id}
              aria-labelledby={`plan-${plan.id}`}
              className={`flex flex-col gap-4 rounded-card border bg-surface p-6 ${
                plan.featured ? "border-primary shadow-elev2" : "border-line"
              }`}
            >
              <div className="flex items-center justify-between gap-2">
                <h3 id={`plan-${plan.id}`} className="text-xl font-semibold text-ink">
                  {lang === "bn" ? plan.nameBn : plan.nameEn}
                </h3>
                {plan.featured ? (
                  <span className="rounded-full bg-primary-soft px-3 py-1 text-xs font-semibold text-primary">
                    {lang === "bn" ? "সবচেয়ে জনপ্রিয়" : "Most popular"}
                  </span>
                ) : null}
              </div>
              <p className="text-ink">
                <span className="nums text-3xl font-bold">{formatBdt(price)}</span>
                <span className="text-sm text-ink-muted">{t.perMonth}</span>
              </p>
              <ul className="flex-1 space-y-2 text-sm text-ink-muted">
                {(lang === "bn" ? plan.featuresBn : plan.featuresEn).map((feature) => (
                  <li key={feature} className="flex gap-2">
                    <span aria-hidden="true" className="text-success">
                      ✓
                    </span>
                    <span>{feature}</span>
                  </li>
                ))}
              </ul>
              <a
                href="#book-demo"
                className={`inline-flex min-h-11 items-center justify-center rounded-control px-4 text-sm font-semibold ${
                  plan.featured
                    ? "bg-primary text-primary-ink"
                    : "border border-ink-muted text-ink hover:bg-primary-soft"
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
