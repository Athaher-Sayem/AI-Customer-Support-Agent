import LeadForm from "../components/LeadForm";
import { useI18n } from "../lib/i18n";

export default function BookDemoSection() {
  const { content } = useI18n();
  return (
    <section id="book-demo" aria-labelledby="book-demo-title" className="border-t border-line bg-surface py-16 lg:py-24">
      <div className="mx-auto grid max-w-6xl gap-10 px-5 sm:px-6 lg:grid-cols-[0.4fr_0.6fr] lg:gap-14">
        <div>
          <p className="font-mono text-[11px] text-ink-muted">BOOK A DEMO</p>
          <h2 id="book-demo-title" className="mt-3 text-3xl font-bold tracking-[-0.03em] text-ink md:text-4xl">
            {content.demo.title}
          </h2>
          <p className="mt-4 max-w-md text-base leading-relaxed text-ink-muted">{content.demo.sub}</p>
          <div className="mt-8 hidden border-t border-line pt-5 font-mono text-[11px] leading-relaxed text-ink-muted lg:block">
            <p>RESPONSE · 1 BUSINESS DAY</p>
            <p className="mt-1">LANGUAGE · EN / বাংলা</p>
          </div>
        </div>
        <div className="rounded-card border border-line bg-canvas p-5 sm:p-8">
          <LeadForm />
        </div>
      </div>
    </section>
  );
}
