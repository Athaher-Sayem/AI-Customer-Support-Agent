import { useEffect, useRef } from "react";

export function usePolling({
  enabled,
  intervalMs,
  onTick,
}: {
  enabled: boolean;
  intervalMs: number;
  onTick: () => void | Promise<void>;
}) {
  const tickRef = useRef(onTick);
  tickRef.current = onTick;

  useEffect(() => {
    if (!enabled) return;
    let cancelled = false;
    let timer: number | null = null;

    const schedule = () => {
      if (cancelled) return;
      if (typeof document !== "undefined" && document.hidden) return;
      timer = window.setTimeout(async () => {
        timer = null;
        await tickRef.current();
        schedule();
      }, intervalMs);
    };

    const onVisibility = () => {
      if (cancelled) return;
      if (document.hidden) {
        if (timer !== null) {
          window.clearTimeout(timer);
          timer = null;
        }
        return;
      }
      void Promise.resolve(tickRef.current()).then(schedule);
    };

    schedule();
    document.addEventListener("visibilitychange", onVisibility);
    return () => {
      cancelled = true;
      if (timer !== null) window.clearTimeout(timer);
      document.removeEventListener("visibilitychange", onVisibility);
    };
  }, [enabled, intervalMs]);
}
