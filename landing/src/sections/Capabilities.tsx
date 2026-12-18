import { DEMO_HANDOFF } from "../content/demo";
import { useI18n } from "../lib/i18n";
import DemoChatBubble from "../components/DemoChatBubble";
import OrderCardShowcase from "../components/OrderCardShowcase";
import ProvenanceShowcase from "../components/ProvenanceShowcase";

export default function Capabilities() {
  const { content } = useI18n();
  const caps = content.capabilities;
  return (
    <section id="capabilities" aria-labelledby="capabilities-title" className="py-16 lg:py-24">
      <div className="mx-auto max-w-6xl space-y-16 px-5 sm:px-6 lg:space-y-24">
        <div className="grid gap-5 lg:grid-cols-[0.42fr_0.58fr] lg:items-end">
          <h2 id="capabilities-title" className="text-3xl font-bold tracking-[-0.03em] text-ink md:text-4xl">
            {caps.title}
          </h2>
          <p className="max-w-xl text-base leading-relaxed text-ink-muted lg:pb-1">{caps.sub}</p>
        </div>

        <ProvenanceShowcase title={caps.provenanceTitle} body={caps.provenanceBody} callouts={caps.callouts} />

        <OrderCardShowcase content={content} />

        <div className="grid items-center gap-10 lg:grid-cols-[0.9fr_1.1fr] lg:gap-14">
          <div>
            <p className="font-mono text-[11px] text-ink-muted">03 / HUMAN HANDOFF</p>
            <h3 className="mt-3 text-2xl font-bold tracking-[-0.025em] text-ink md:text-3xl">{caps.handoffTitle}</h3>
            <p className="mt-4 text-base leading-relaxed text-ink-muted">{caps.handoffBody}</p>
          </div>
          <div className="relative">
            <div
              aria-hidden="true"
              className="absolute -bottom-3 -left-3 -right-3 -top-3 -z-10 rounded-overlay border border-line bg-sunken sm:-bottom-4 sm:-left-4 sm:-right-4 sm:-top-4"
            />
            <div className="space-y-3 rounded-card border border-line bg-surface p-5 sm:p-6">
              <div className="flex items-center justify-between gap-2 border-b border-line pb-3">
                <span className="font-display text-sm font-semibold text-ink">Nusrat Fashion · support</span>
                <span className="inline-flex items-center gap-1.5 font-mono text-[10px] text-ink-muted">
                  <span className="h-1.5 w-1.5 rounded-full bg-accent" aria-hidden="true" />
                  HANDOFF
                </span>
              </div>
              {DEMO_HANDOFF.map((message, index) => (
                <DemoChatBubble key={index} role={message.role as "customer" | "bot" | "agent"} lang="bn">
                  {message.text}
                </DemoChatBubble>
              ))}
            </div>
          </div>
        </div>

        <div className="grid items-start gap-10 lg:grid-cols-[0.88fr_1.12fr] lg:gap-14">
          <div>
            <p className="font-mono text-[11px] text-ink-muted">04 / KNOWLEDGE GAPS</p>
            <h3 className="mt-3 text-2xl font-bold tracking-[-0.025em] text-ink md:text-3xl">{caps.gapsTitle}</h3>
            <p className="mt-4 text-base leading-relaxed text-ink-muted">{caps.gapsBody}</p>
          </div>
          <div className="overflow-hidden rounded-card border border-line bg-surface">
            <div className="flex items-center justify-between border-b border-line bg-canvas px-4 py-2.5 font-mono text-[10px] text-ink-muted">
              <span>QUESTION CLUSTERS</span>
              <span>OPEN</span>
            </div>
            <ul>
              {caps.gaps.map((gap, index) => (
                <li
                  key={gap.question}
                  className="grid grid-cols-[auto_minmax(0,1fr)_auto] items-center gap-3 border-b border-line px-4 py-3.5 last:border-b-0"
                >
                  <span className="nums w-6 font-mono text-[10px] text-ink-muted">
                    {String(index + 1).padStart(2, "0")}
                  </span>
                  <span className="min-w-0 text-sm font-medium text-ink">{gap.question}</span>
                  <span className="flex items-center gap-2">
                    <span className="nums font-display text-lg font-bold leading-none text-ink">×{gap.count}</span>
                    <span className="rounded-xs border border-line-strong px-1.5 py-0.5 font-mono text-[10px] text-ink-muted">
                      {caps.answerIt}
                    </span>
                  </span>
                </li>
              ))}
            </ul>
          </div>
        </div>
      </div>
    </section>
  );
}
