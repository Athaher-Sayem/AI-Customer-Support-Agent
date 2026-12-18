import type { ReactNode } from "react";

export default function StorefrontFrame({
  url,
  storeName,
  children,
}: {
  url: string;
  storeName: string;
  children: ReactNode;
}) {
  return (
    <div className="overflow-hidden rounded-overlay border border-line bg-surface shadow-elev3">
      <div className="flex items-center justify-between gap-3 border-b border-line bg-surface px-4 py-2.5">
        <div className="flex min-w-0 items-center gap-2">
          <span className="h-1.5 w-1.5 shrink-0 rounded-full bg-accent" aria-hidden="true" />
          <span className="truncate font-mono text-[11px] text-ink-muted">{url}</span>
        </div>
        <span className="shrink-0 font-mono text-[10px] text-ink-muted">{storeName}</span>
      </div>
      {children}
    </div>
  );
}
