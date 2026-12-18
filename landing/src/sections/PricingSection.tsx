import PricingTable from "../components/PricingTable";
import { useI18n } from "../lib/i18n";

export default function PricingSection() {
  const { content } = useI18n();
  return (
    <section id="pricing" aria-labelledby="pricing-title" className="mx-auto max-w-6xl px-5 py-16 sm:px-6 lg:py-24">
      <div className="mb-10 grid gap-5 lg:grid-cols-[0.42fr_0.58fr] lg:items-end">
        <h2 id="pricing-title" className="text-3xl font-bold tracking-[-0.03em] text-ink md:text-4xl">
          {content.pricing.title}
        </h2>
        <p className="max-w-xl text-base leading-relaxed text-ink-muted lg:pb-1">{content.pricing.sub}</p>
      </div>
      <PricingTable />
    </section>
  );
}
