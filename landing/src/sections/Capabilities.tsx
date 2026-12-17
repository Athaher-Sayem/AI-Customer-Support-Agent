import { DEMO_HANDOFF } from "../content/demo";
import { useI18n } from "../lib/i18n";
import DemoChatBubble from "../components/DemoChatBubble";
import OrderCardShowcase from "../components/OrderCardShowcase";
import ProvenanceShowcase from "../components/ProvenanceShowcase";

export default function Capabilities() {
  const { content } = useI18n();
  const caps = content.capabilities;
  return (
    <section id="capabilities" aria-labelledby="capabilities-title" className="mx-auto max-w-6xl space-y-8 px-4 py-14">
      <div>
        <h2 id="capabilities-title" className="text-3xl font-bold text-ink">
          {caps.title}
        </h2>
        <p className="mt-2 max-w-2xl text-md text-ink-muted">{caps.sub}</p>
      </div>

      <ProvenanceShowcase title={caps.provenanceTitle} body={caps.provenanceBody} callouts={caps.callouts} />

      <div className="grid gap-6 lg:grid-cols-2">
        <OrderCardShowcase content={content} />
        <div className="rounded-card border border-line bg-surface p-5">
          <h3 className="text-base font-semibold text-ink">{caps.handoffTitle}</h3>
          <p className="mt-2 text-sm leading-relaxed text-ink-muted">{caps.handoffBody}</p>
          <div className="mt-4 space-y-2 rounded-card border border-line bg-canvas p-4">
            {DEMO_HANDOFF.map((message, index) => (
              <DemoChatBubble
                key={index}
                role={message.role as "customer" | "bot" | "agent"}
                lang="bn"
              >
                {message.text}
              </DemoChatBubble>
            ))}
          </div>
        </div>
      </div>

      <div className="grid gap-6 rounded-card border border-line bg-surface p-6 lg:grid-cols-[0.9fr_1.1fr]">
        <div>
          <h3 className="text-xl font-semibold text-ink">{caps.gapsTitle}</h3>
          <p className="mt-2 text-sm leading-relaxed text-ink-muted">{caps.gapsBody}</p>
        </div>
        <ul className="space-y-2">
          {caps.gaps.map((gap) => (
            <li
              key={gap.question}
              className="flex flex-wrap items-center justify-between gap-3 rounded-card border border-line bg-canvas px-4 py-3"
            >
              <span className="text-sm font-medium text-ink">{gap.question}</span>
              <span className="flex items-center gap-2">
                <span className="nums rounded-full bg-primary-soft px-2.5 py-0.5 text-xs font-semibold text-primary">
                  ×{gap.count}
                </span>
                <span className="rounded-control bg-primary px-3 py-1.5 text-xs font-semibold text-primary-ink">
                  {caps.answerIt}
                </span>
              </span>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}
