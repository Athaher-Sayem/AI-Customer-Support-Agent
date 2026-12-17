import LeadForm from "../components/LeadForm";
import { useI18n } from "../lib/i18n";

export default function BookDemoSection() {
  const { content } = useI18n();
  return (
    <section id="book-demo" aria-labelledby="book-demo-title" className="bg-surface py-14">
      <div className="mx-auto grid max-w-6xl gap-8 px-4 lg:grid-cols-[0.85fr_1.15fr]">
        <div>
          <h2 id="book-demo-title" className="text-3xl font-bold text-ink">
            {content.demo.title}
          </h2>
          <p className="mt-3 text-md leading-relaxed text-ink-muted">{content.demo.sub}</p>
        </div>
        <div className="rounded-card border border-line bg-canvas p-6">
          <LeadForm />
        </div>
      </div>
    </section>
  );
}
