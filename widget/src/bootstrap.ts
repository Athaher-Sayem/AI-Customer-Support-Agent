import tokensCss from "../../packages/design/src/tokens.css?inline";
import { pickReadableText } from "../../packages/design/src/lib/contrast";

import { WidgetApi } from "./api";
import { normalizeConfig, type WidgetConfig, type WidgetLanguage } from "./config";
import { t } from "./i18n";

export type MountProps = {
  apiBase: string;
  widgetKey: string;
  config: WidgetConfig;
  language: WidgetLanguage;
  demo: string;
  onMinimize: () => void;
  onUnread: () => void;
};

export type AppModule = {
  mount(container: HTMLElement, props: MountProps): void;
};

type AppLoader = (url: string) => Promise<AppModule>;
const nativeImport = new Function("url", "return import(url)") as AppLoader;
let appLoader: AppLoader = (url) => nativeImport(url);

export function setAppLoader(loader: AppLoader) {
  appLoader = loader;
}

function tokenVariables(css: string): string {
  const match = /^html,\s*$/m.exec(css);
  return match && match.index > 0 ? css.slice(0, match.index) : css;
}

function minifyCss(css: string): string {
  return css
    .replace(/\/\*[\s\S]*?\*\//g, "")
    .replace(/\s+/g, " ")
    .replace(/\s*([{}:;,>])\s*/g, "$1")
    .trim();
}

export function widgetCss(): string {
  return `
.asc-root { font-family: "ASC Instrument", "ASC Anek Bangla", system-ui, -apple-system, sans-serif; font-size: 14px; line-height: 1.55; color: var(--ink); text-align: left; }
.asc-root *, .asc-root *::before, .asc-root *::after { box-sizing: border-box; }
.asc-root button { font: inherit; color: inherit; }
.asc-root button:not(:disabled):active { transform: scale(0.97); }
.asc-launcher { position: fixed; bottom: 20px; right: 20px; width: 56px; height: 56px; display: inline-flex; align-items: center; justify-content: center; border: 1px solid var(--line-strong); border-radius: 9999px; background: var(--asc-brand, var(--primary)); color: var(--asc-brand-ink, var(--primary-ink)); box-shadow: var(--shadow-3); cursor: pointer; z-index: 2147483000; padding: 0; transition: transform 140ms cubic-bezier(0.23, 1, 0.32, 1), box-shadow 140ms ease; }
.asc-launcher[data-position="left"] { left: 20px; right: auto; }
.asc-launcher[data-shape="rounded"] { border-radius: 16px; }
.asc-launcher[data-shape="square"] { border-radius: 8px; }
.asc-launcher:hover { transform: translateY(-2px); }
.asc-launcher:active { transform: scale(0.96); }
.asc-launcher:focus-visible { outline: 2px solid var(--ink); outline-offset: 3px; }
.asc-unread { position: absolute; top: 2px; right: 2px; width: 13px; height: 13px; border-radius: 3px; background: var(--accent); border: 2px solid var(--surface); box-shadow: var(--shadow-1); }
.asc-unread[hidden] { display: none; }
.asc-greeting { position: fixed; bottom: 88px; right: 20px; max-width: 272px; padding: 11px 13px; border-radius: 10px; border: 1px solid var(--line); border-left: 2px solid var(--accent); background: var(--surface); color: var(--ink); box-shadow: var(--shadow-2); z-index: 2147483000; display: flex; gap: 8px; align-items: flex-start; font-size: 13px; line-height: 1.5; animation: asc-greeting-in 180ms cubic-bezier(0.23, 1, 0.32, 1); }
.asc-greeting[data-position="left"] { left: 20px; right: auto; }
.asc-greeting[hidden] { display: none; }
.asc-greeting button { border: 0; background: transparent; cursor: pointer; min-width: 32px; min-height: 32px; border-radius: 6px; color: var(--ink-muted); }
.asc-inline { position: absolute; inset: 0; }
.asc-inline .asc-launcher, .asc-inline .asc-greeting { position: absolute; }
@keyframes asc-greeting-in { from { opacity: 0; transform: translateY(6px); } to { opacity: 1; transform: translateY(0); } }
@media (prefers-reduced-motion: reduce) {
  .asc-root *, .asc-root *::before, .asc-root *::after { animation-duration: 0.001ms !important; transition-duration: 0.001ms !important; }
}
`;
}

export function injectFonts(assetBase: string): HTMLStyleElement {
  const existing = document.getElementById("asc-fonts") as HTMLStyleElement | null;
  if (existing) return existing;
  const style = document.createElement("style");
  style.id = "asc-fonts";
  const base = assetBase.endsWith("/") ? assetBase : `${assetBase}/`;
  style.textContent = `
@font-face { font-family: "ASC Bricolage"; src: url("${base}fonts/bricolage-grotesque-latin-wght-normal.woff2") format("woff2"); font-weight: 200 800; font-display: swap; }
@font-face { font-family: "ASC Instrument"; src: url("${base}fonts/instrument-sans-latin-wght-normal.woff2") format("woff2"); font-weight: 400 700; font-display: swap; }
@font-face { font-family: "ASC Mono"; src: url("${base}fonts/jetbrains-mono-latin-wght-normal.woff2") format("woff2"); font-weight: 100 800; font-display: swap; }
@font-face { font-family: "ASC Anek Bangla"; src: url("${base}fonts/anek-bangla-bengali-400-normal.woff2") format("woff2"); font-weight: 400; font-display: swap; }
@font-face { font-family: "ASC Anek Bangla"; src: url("${base}fonts/anek-bangla-bengali-600-normal.woff2") format("woff2"); font-weight: 600; font-display: swap; }
@font-face { font-family: "ASC Anek Bangla"; src: url("${base}fonts/anek-bangla-bengali-700-normal.woff2") format("woff2"); font-weight: 700; font-display: swap; }
`;
  document.head.appendChild(style);
  return style;
}

function applyBrand(root: HTMLElement, config: WidgetConfig) {
  const color = config.brand_color || "";
  if (/^#[0-9a-fA-F]{6}$/.test(color)) {
    root.style.setProperty("--asc-brand", color);
    root.style.setProperty("--asc-brand-ink", pickReadableText(color));
  } else {
    root.style.removeProperty("--asc-brand");
    root.style.removeProperty("--asc-brand-ink");
  }
}

export type WidgetController = {
  host: HTMLDivElement;
  shadow: ShadowRoot;
  launcher: HTMLButtonElement;
  open: () => void;
  minimize: () => void;
  destroy: () => void;
  getConfig: () => WidgetConfig;
};

export function initWidget(options: { script?: HTMLScriptElement | null } = {}): WidgetController | null {
  const script = options.script ?? (document.currentScript as HTMLScriptElement | null);
  const key = script?.dataset?.key;
  if (!script || !key) {
    console.warn("[ASC widget] Missing data-key on the widget script tag.");
    return null;
  }
  const scriptUrl = script.src || window.location.href;
  const assetBase = new URL(".", scriptUrl).href;
  const apiBase = script.dataset.apiBase || new URL(scriptUrl).origin;
  const inline = script.dataset.inline === "true";
  const demo = script.dataset.demo || "";
  injectFonts(assetBase);

  document.getElementById("asc-widget-host")?.remove();
  const host = document.createElement("div");
  host.id = "asc-widget-host";
  if (inline) {
    host.style.position = "relative";
    host.style.display = "block";
    host.style.width = "100%";
    host.style.height = "100%";
  }
  const mountParent = inline && script.parentElement ? script.parentElement : document.body;
  mountParent.appendChild(host);
  const shadow = host.attachShadow({ mode: "open" });
  const style = document.createElement("style");
  style.textContent = minifyCss(tokenVariables(tokensCss)) + minifyCss(widgetCss());
  shadow.appendChild(style);
  const wrapper = document.createElement("div");
  wrapper.className = `asc-root${inline ? " asc-inline" : ""}`;
  wrapper.setAttribute("lang", "en");
  shadow.appendChild(wrapper);
  const dark = typeof window.matchMedia === "function" && window.matchMedia("(prefers-color-scheme: dark)").matches;
  if (dark) wrapper.classList.add("dark");

  let config = normalizeConfig(null);
  let language: WidgetLanguage = config.default_language;
  const launcher = document.createElement("button");
  launcher.type = "button";
  launcher.className = "asc-launcher";
  launcher.setAttribute("aria-expanded", "false");
  launcher.innerHTML =
    '<svg aria-hidden="true" width="26" height="26" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="M21 12a8.5 8.5 0 0 1-8.5 8.5H5l-2 2V12A8.5 8.5 0 0 1 11.5 3.5h1A8.5 8.5 0 0 1 21 12Z"/></svg><span class="asc-unread" hidden></span>';
  const unreadDot = launcher.querySelector(".asc-unread") as HTMLSpanElement;
  wrapper.appendChild(launcher);
  const greetingBubble = document.createElement("div");
  greetingBubble.className = "asc-greeting";
  greetingBubble.hidden = true;
  greetingBubble.setAttribute("role", "status");
  wrapper.appendChild(greetingBubble);

  let appContainer: HTMLDivElement | null = null;
  let appMounted = false;
  let opened = false;
  let minimized = false;
  let destroyed = false;
  let greetingTimer: number | null = null;

  const applyConfig = () => {
    applyBrand(wrapper, config);
    launcher.dataset.position = config.launcher_position;
    launcher.dataset.shape = config.launcher_shape;
    greetingBubble.dataset.position = config.launcher_position;
    launcher.setAttribute("aria-label", t("openChat", language));
    wrapper.setAttribute("lang", language);
    launcher.setAttribute("lang", language);
  };

  const hideGreeting = () => {
    if (greetingTimer !== null) window.clearTimeout(greetingTimer);
    greetingTimer = null;
    greetingBubble.hidden = true;
  };

  const scheduleGreeting = () => {
    if (demo || greetingTimer !== null) return;
    if (window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) return;
    try {
      if (sessionStorage.getItem("asc:greeting-shown") === "1") return;
    } catch {
      // storage unavailable: still allow greeting once per page load
    }
    greetingTimer = window.setTimeout(() => {
      greetingTimer = null;
      if (opened || destroyed) return;
      greetingBubble.textContent = config.greeting[language] || t("greetingFallback", language);
      greetingBubble.hidden = false;
      try {
        sessionStorage.setItem("asc:greeting-shown", "1");
      } catch {
        // ignore
      }
    }, 6000);
  };

  const setUnread = (visible: boolean) => {
    unreadDot.hidden = !visible;
  };

  const dispatchMinimized = (value: boolean) => {
    appContainer?.dispatchEvent(new CustomEvent("asc:minimized", { detail: { minimized: value } }));
  };

  const focusComposer = () => {
    window.setTimeout(() => {
      const field = appContainer?.querySelector<HTMLElement>("textarea, input, button");
      field?.focus();
    }, 0);
  };

  const open = () => {
    if (opened || destroyed) {
      if (opened && minimized) minimizeOpen();
      return;
    }
    opened = true;
    minimized = false;
    hideGreeting();
    setUnread(false);
    if (!appMounted) {
      appMounted = true;
      appContainer = document.createElement("div");
      appContainer.className = "asc-app-container";
      wrapper.appendChild(appContainer);
      const container = appContainer;
      appLoader(`${assetBase}app.js`)
        .then((module) => {
          if (destroyed) return;
          module.mount(container, {
            apiBase,
            widgetKey: key,
            config: normalizeConfig(config),
            language,
            demo,
            onMinimize: () => minimize(),
            onUnread: () => {
              if (minimized) setUnread(true);
            },
          });
          container.hidden = false;
          launcher.hidden = true;
          launcher.setAttribute("aria-expanded", "true");
          dispatchMinimized(false);
          focusComposer();
        })
        .catch((error) => {
          console.error("[ASC widget] Failed to load chat app", error);
          opened = false;
          appMounted = false;
          container.remove();
          appContainer = null;
          launcher.hidden = false;
        });
    } else if (appContainer) {
      minimizeOpen();
    }
  };

  const minimizeOpen = () => {
    minimized = false;
    setUnread(false);
    hideGreeting();
    if (appContainer) appContainer.hidden = false;
    launcher.hidden = true;
    launcher.setAttribute("aria-expanded", "true");
    dispatchMinimized(false);
    focusComposer();
  };

  const minimize = () => {
    minimized = true;
    if (appContainer) appContainer.hidden = true;
    launcher.hidden = false;
    launcher.setAttribute("aria-expanded", "false");
    dispatchMinimized(true);
    launcher.focus();
  };

  launcher.addEventListener("click", () => open());

  const api = new WidgetApi(apiBase, key);
  api
    .getConfig()
    .then((raw) => {
      if (destroyed) return;
      config = normalizeConfig(raw);
      if (!config.supported_languages.includes(language)) language = config.default_language;
      applyConfig();
      if (demo) open();
      else scheduleGreeting();
    })
    .catch(() => {
      applyConfig();
      if (demo) open();
      else scheduleGreeting();
    });
  applyConfig();

  const controller: WidgetController = {
    host,
    shadow,
    launcher,
    open,
    minimize,
    destroy: () => {
      destroyed = true;
      hideGreeting();
      host.remove();
    },
    getConfig: () => config,
  };
  (host as unknown as { __ascWidget?: WidgetController }).__ascWidget = controller;
  return controller;
}

const current = typeof document !== "undefined" ? (document.currentScript as HTMLScriptElement | null) : null;
if (current && current.dataset && current.dataset.key) {
  initWidget({ script: current });
}
