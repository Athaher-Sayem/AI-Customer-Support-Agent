import { createRoot } from "react-dom/client";

import type { MountProps } from "../bootstrap";
import App from "./App";
import { injectAppStyles } from "./styles";

export function mount(container: HTMLElement, props: MountProps) {
  injectAppStyles(container);
  const minimizedRef = { current: false };
  const listener = (event: Event) => {
    const detail = (event as CustomEvent<{ minimized?: boolean }>).detail;
    minimizedRef.current = Boolean(detail?.minimized);
  };
  container.addEventListener("asc:minimized", listener);
  const root = createRoot(container);
  root.render(
    <App
      apiBase={props.apiBase}
      widgetKey={props.widgetKey}
      config={props.config}
      language={props.language}
      demo={props.demo}
      container={container}
      minimizedRef={minimizedRef}
      onMinimize={props.onMinimize}
      onUnread={props.onUnread}
    />,
  );
  return () => {
    container.removeEventListener("asc:minimized", listener);
    root.unmount();
  };
}
