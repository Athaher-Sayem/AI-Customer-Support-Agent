import { useI18n } from "../lib/i18n";

export default function HowItWorks() {
  const { content } = useI18n();
  return (
    <section id="how-it-works" aria-labelledby="how-title" className="border-t border-line bg-surface py-16 lg:py-24">
      <div className="mx-auto max-w-6xl px-5 sm:px-6">
        <div className="grid gap-6 lg:grid-cols-[0.42fr_0.58fr] lg:items-end">
          <h2 id="how-title" className="text-3xl font-bold tracking-[-0.03em] text-ink md:text-4xl">
            {content.how.title}
          </h2>
          <p className="max-w-xl text-base leading-relaxed text-ink-muted lg:pb-1">{content.how.sub}</p>
        </div>
        <ol className="mt-12 grid border-t border-line md:grid-cols-3">
          {content.how.steps.map((step, index) => (
            <li
              key={step.title}
              className="border-b border-line py-7 md:border-b-0 md:border-r md:px-7 md:first:pl-0 md:last:border-r-0 md:last:pr-0"
            >
              <span className="font-mono text-[11px] text-ink-muted">0{index + 1}</span>
              <h3 className="mt-3 font-display text-xl font-semibold leading-snug tracking-tight text-ink">
                {step.title}
              </h3>
              <p className="mt-3 text-sm leading-relaxed text-ink-muted">{step.body}</p>
            </li>
          ))}
        </ol>
      </div>
    </section>
  );
}
