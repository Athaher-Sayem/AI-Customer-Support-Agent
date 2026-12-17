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
      <div className="flex items-center gap-2 border-b border-line bg-canvas px-4 py-2.5">
        <span className="flex gap-1.5" aria-hidden="true">
          <i className="h-2.5 w-2.5 rounded-full bg-line" />
          <i className="h-2.5 w-2.5 rounded-full bg-line" />
          <i className="h-2.5 w-2.5 rounded-full bg-line" />
        </span>
        <span className="min-w-0 flex-1 truncate rounded-full border border-line bg-surface px-3 py-1 text-xs text-ink-muted">
          {url}
        </span>
        <span className="hidden text-xs font-semibold text-ink sm:inline">{storeName}</span>
      </div>
      {children}
    </div>
  );
}
