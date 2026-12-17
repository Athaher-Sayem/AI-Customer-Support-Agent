import PricingTable from "../components/PricingTable";
import { useI18n } from "../lib/i18n";

export default function PricingSection() {
  const { content } = useI18n();
  return (
    <section id="pricing" aria-labelledby="pricing-title" className="mx-auto max-w-6xl px-4 py-14">
      <div className="mx-auto mb-8 max-w-2xl text-center">
        <h2 id="pricing-title" className="text-3xl font-bold text-ink">
          {content.pricing.title}
        </h2>
        <p className="mt-2 text-md text-ink-muted">{content.pricing.sub}</p>
      </div>
      <PricingTable />
    </section>
  );
}
