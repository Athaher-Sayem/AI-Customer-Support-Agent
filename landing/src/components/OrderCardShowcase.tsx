import type { Content } from "../content/en";

const STEPS = ["Order placed", "Confirmed", "Shipped", "Out for delivery", "Delivered"];

export default function OrderCardShowcase({ content }: { content: Content }) {
  return (
    <div className="grid items-center gap-10 lg:grid-cols-[0.88fr_1.12fr] lg:gap-14">
      <div>
        <p className="font-mono text-[11px] text-ink-muted">02 / ORDER TRACKING</p>
        <h3 className="mt-3 text-2xl font-bold tracking-[-0.025em] text-ink md:text-3xl">
          {content.capabilities.orderTitle}
        </h3>
        <p className="mt-4 text-base leading-relaxed text-ink-muted">{content.capabilities.orderBody}</p>
        <p className="mt-5 inline-flex items-center gap-2 rounded-control border border-line bg-surface px-3 py-2 font-mono text-[11px] text-ink-muted">
          <span className="h-1.5 w-1.5 rounded-full bg-accent" aria-hidden="true" />
          VERIFIED · ORDER + PHONE LAST 4
        </p>
      </div>
      <div className="relative">
        <div
          aria-hidden="true"
          className="absolute -bottom-3 -left-3 -right-3 -top-3 -z-10 rounded-overlay border border-line bg-sunken sm:-bottom-4 sm:-left-4 sm:-right-4 sm:-top-4"
        />
        <div className="rounded-card border border-line bg-surface p-5 sm:p-6">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h4 className="font-display text-base font-semibold text-ink">Order status</h4>
            <span className="rounded-xs bg-success-soft px-2 py-1 font-mono text-[10px] font-medium text-success">
              Shipped
            </span>
          </div>
          <div className="mt-4 flex items-center justify-between border-t border-line pt-3 text-sm">
            <span className="text-ink-muted">Order</span>
            <strong className="nums font-mono text-xs text-ink">ORD-2026-000101</strong>
          </div>
          <ol className="mt-5 grid grid-cols-5 gap-1.5 text-center text-[11px] text-ink-muted">
            {STEPS.map((step, index) => {
              const done = index <= 2;
              return (
                <li key={step} className="flex flex-col items-center gap-1.5">
                  <span
                    aria-hidden="true"
                    className={`flex h-7 w-7 items-center justify-center rounded-control border font-mono text-[10px] ${
                      done ? "border-success bg-success-soft text-success" : "border-line-strong bg-canvas"
                    }`}
                  >
                    {done ? "✓" : index + 1}
                  </span>
                  <span className={done ? "font-semibold text-success" : ""}>{step}</span>
                </li>
              );
            })}
          </ol>
          <div className="mt-5 grid gap-2 border-t border-line pt-4 text-xs text-ink-muted sm:grid-cols-3">
            <span>
              Courier <strong className="block font-medium text-ink">Pathao</strong>
            </span>
            <span>
              Tracking <strong className="nums block font-mono text-[11px] font-medium text-ink">PTH-1001</strong>
            </span>
            <span>
              ETA <strong className="block font-medium text-ink">20 Dec 2026</strong>
            </span>
          </div>
        </div>
      </div>
    </div>
  );
}
