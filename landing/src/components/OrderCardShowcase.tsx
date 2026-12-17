import type { Content } from "../content/en";

const STEPS = ["Order placed", "Confirmed", "Shipped", "Out for delivery", "Delivered"];

export default function OrderCardShowcase({ content }: { content: Content }) {
  return (
    <div className="rounded-card border border-line bg-surface p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-base font-semibold text-ink">{content.capabilities.orderTitle}</h3>
        <span className="rounded-full bg-primary-soft px-3 py-1 text-xs font-semibold text-primary">
          Shipped
        </span>
      </div>
      <p className="mt-2 text-sm text-ink-muted">{content.capabilities.orderBody}</p>
      <div className="mt-4 rounded-card border border-line bg-canvas p-4">
        <div className="flex flex-wrap items-center justify-between gap-2 text-sm">
          <span className="text-ink-muted">Order</span>
          <strong className="nums text-ink">ORD-2026-000101</strong>
        </div>
        <ol className="mt-4 grid grid-cols-5 gap-1 text-center text-[11px] text-ink-muted">
          {STEPS.map((step, index) => {
            const done = index <= 2;
            return (
              <li key={step} className="flex flex-col items-center gap-1">
                <span
                  aria-hidden="true"
                  className={`flex h-6 w-6 items-center justify-center rounded-full border-2 text-xs ${
                    done ? "border-success bg-primary-soft text-success" : "border-line bg-surface"
                  }`}
                >
                  {done ? "✓" : index + 1}
                </span>
                <span className={done ? "font-semibold text-success" : ""}>{step}</span>
              </li>
            );
          })}
        </ol>
        <div className="mt-4 flex flex-wrap justify-between gap-2 text-xs text-ink-muted">
          <span>Courier: <strong className="text-ink">Pathao</strong></span>
          <span>Tracking: <strong className="nums text-ink">PTH-1001</strong></span>
          <span>ETA: <strong className="text-ink">20 Dec 2026</strong></span>
        </div>
      </div>
    </div>
  );
}
