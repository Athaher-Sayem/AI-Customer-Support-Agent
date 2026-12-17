import { useI18n } from "../lib/i18n";

export default function HowItWorks() {
  const { content } = useI18n();
  return (
    <section id="how-it-works" aria-labelledby="how-title" className="bg-surface py-14">
      <div className="mx-auto max-w-6xl px-4">
        <h2 id="how-title" className="text-3xl font-bold text-ink">
          {content.how.title}
        </h2>
        <p className="mt-2 max-w-2xl text-md text-ink-muted">{content.how.sub}</p>
        <ol className="mt-8 grid gap-6 md:grid-cols-3">
          {content.how.steps.map((step, index) => (
            <li key={step.title} className="border-t-2 border-primary pt-4">
              <span className="nums text-sm font-bold text-primary">0{index + 1}</span>
              <h3 className="mt-2 text-xl font-semibold text-ink">{step.title}</h3>
              <p className="mt-2 text-sm leading-relaxed text-ink-muted">{step.body}</p>
            </li>
          ))}
        </ol>
      </div>
    </section>
  );
}
