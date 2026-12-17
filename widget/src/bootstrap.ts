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

export function widgetCss(): string {
  return `
.asc-root { font-family: "ASC Plus Jakarta Sans", "ASC Anek Bangla", system-ui, -apple-system, sans-serif; font-size: 14px; line-height: 1.5; color: var(--ink); text-align: left; }
.asc-root *, .asc-root *::before, .asc-root *::after { box-sizing: border-box; }
.asc-root button, .asc-root input, .asc-root textarea { font: inherit; color: inherit; }
.asc-launcher { position: fixed; bottom: 20px; right: 20px; width: 56px; height: 56px; display: inline-flex; align-items: center; justify-content: center; border: 0; border-radius: 9999px; background: var(--asc-brand, var(--primary)); color: var(--asc-brand-ink, var(--primary-ink)); box-shadow: var(--shadow-3); cursor: pointer; z-index: 2147483000; padding: 0; transition: transform 150ms ease; }
.asc-launcher[data-position="left"] { left: 20px; right: auto; }
.asc-launcher[data-shape="rounded"] { border-radius: 18px; }
.asc-launcher[data-shape="square"] { border-radius: 12px; }
.asc-launcher:hover { transform: translateY(-1px); }
.asc-launcher:focus-visible { outline: 2px solid var(--primary); outline-offset: 3px; }
.asc-unread { position: absolute; top: 4px; right: 4px; width: 12px; height: 12px; border-radius: 9999px; background: var(--accent); border: 2px solid var(--surface); }
.asc-unread[hidden] { display: none; }
.asc-greeting { position: fixed; bottom: 88px; right: 20px; max-width: 260px; padding: 12px 14px; border-radius: 16px; background: var(--surface); color: var(--ink); border: 1px solid var(--line); box-shadow: var(--shadow-2); z-index: 2147483000; display: flex; gap: 8px; align-items: flex-start; font-size: 14px; }
.asc-greeting[data-position="left"] { left: 20px; right: auto; }
.asc-greeting[hidden] { display: none; }
.asc-greeting button { border: 0; background: transparent; cursor: pointer; min-width: 32px; min-height: 32px; border-radius: 8px; color: var(--ink-muted); }
.asc-app-container[hidden] { display: none; }
.asc-window { position: fixed; bottom: 92px; right: 20px; width: 380px; height: 620px; max-height: calc(100vh - 112px); display: flex; flex-direction: column; background: var(--surface); color: var(--ink); border: 1px solid var(--line); border-radius: 20px; box-shadow: var(--shadow-3); overflow: hidden; z-index: 2147483000; }
.asc-window[data-position="left"] { left: 20px; right: auto; }
.asc-inline { position: absolute; inset: 0; }
.asc-inline .asc-launcher, .asc-inline .asc-greeting { position: absolute; }
.asc-inline .asc-window { position: absolute; inset: 0; width: 100%; height: 100%; max-height: 100%; border-radius: 16px; }
.asc-header { display: flex; align-items: center; gap: 10px; padding: 12px 14px; border-bottom: 1px solid var(--line); background: var(--surface); }
.asc-avatar { width: 36px; height: 36px; border-radius: 9999px; display: inline-flex; align-items: center; justify-content: center; background: var(--asc-brand, var(--primary)); color: var(--asc-brand-ink, var(--primary-ink)); font-weight: 700; overflow: hidden; flex: 0 0 auto; }
.asc-avatar img { width: 100%; height: 100%; object-fit: cover; }
.asc-header-meta { min-width: 0; flex: 1; }
.asc-title { margin: 0; font-size: 14px; font-weight: 600; color: var(--ink); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.asc-status { display: flex; align-items: center; gap: 6px; font-size: 12px; color: var(--ink-muted); }
.asc-dot { width: 8px; height: 8px; border-radius: 9999px; background: var(--success); flex: 0 0 auto; }
.asc-dot[data-offline="true"] { background: var(--ink-muted); }
.asc-icon-btn { min-width: 44px; min-height: 44px; border: 0; background: transparent; border-radius: 8px; cursor: pointer; display: inline-flex; align-items: center; justify-content: center; color: var(--ink); }
.asc-icon-btn:hover { background: var(--primary-soft); }
.asc-icon-btn:focus-visible { outline: 2px solid var(--primary); outline-offset: 2px; }
.asc-lang-btn { font-size: 12px; font-weight: 600; padding: 0 10px; }
.asc-menu { position: absolute; top: 56px; right: 12px; z-index: 2; min-width: 180px; padding: 6px; border-radius: 12px; border: 1px solid var(--line); background: var(--surface-raised); box-shadow: var(--shadow-2); display: flex; flex-direction: column; }
.asc-menu button { min-height: 44px; text-align: left; border: 0; background: transparent; border-radius: 8px; padding: 8px 10px; cursor: pointer; color: var(--ink); }
.asc-menu button:hover { background: var(--primary-soft); }
.asc-messages { flex: 1; overflow-y: auto; padding: 14px; display: flex; flex-direction: column; gap: 10px; background: var(--canvas); }
.asc-banners { padding: 0 14px 8px; display: flex; flex-direction: column; gap: 6px; }
.asc-banner { display: flex; align-items: center; justify-content: space-between; gap: 8px; font-size: 12px; padding: 8px 10px; border-radius: 10px; border: 1px solid var(--accent); background: var(--surface); color: var(--ink); }
.asc-banner[data-kind="info"] { border-color: var(--line); }
.asc-banner[data-kind="error"] { border-color: var(--danger); }
.asc-banner button { min-height: 36px; border: 1px solid var(--line); background: var(--surface); border-radius: 8px; padding: 4px 10px; cursor: pointer; }
.asc-empty { padding: 12px 4px; display: flex; flex-direction: column; gap: 10px; }
.asc-empty h2 { margin: 0; font-size: 16px; font-weight: 600; }
.asc-suggestions { display: flex; flex-wrap: wrap; gap: 8px; }
.asc-chip { min-height: 40px; padding: 8px 12px; border-radius: 9999px; border: 1px solid var(--line); background: var(--surface); color: var(--ink); cursor: pointer; font-size: 13px; text-align: left; }
.asc-chip:hover { border-color: var(--primary); background: var(--primary-soft); }
.asc-chip:focus-visible { outline: 2px solid var(--primary); outline-offset: 2px; }
.asc-msg { display: flex; flex-direction: column; gap: 4px; max-width: 86%; }
.asc-msg[data-role="customer"] { align-self: flex-end; align-items: flex-end; }
.asc-msg[data-role="bot"], .asc-msg[data-role="agent"] { align-self: flex-start; }
.asc-msg-label { font-size: 11px; color: var(--ink-muted); }
.asc-msg-body { display: flex; gap: 8px; align-items: flex-start; }
.asc-msg[data-role="customer"] .asc-msg-body { flex-direction: row-reverse; }
.asc-msg-content { padding: 10px 12px; border-radius: 16px; background: var(--surface); color: var(--ink); border: 1px solid var(--line); line-height: inherit; overflow-wrap: anywhere; }
.asc-msg[data-role="customer"] .asc-msg-content { background: var(--asc-brand, var(--primary)); color: var(--asc-brand-ink, var(--primary-ink)); border-color: transparent; }
.asc-msg-content[lang="bn"], .asc-root[lang="bn"] .asc-msg-content { line-height: 1.75; }
.asc-msg-content p { margin: 0 0 6px; }
.asc-msg-content p:last-child { margin-bottom: 0; }
.asc-msg-content ul, .asc-msg-content ol { margin: 4px 0 6px; padding-left: 20px; }
.asc-msg-content a { color: inherit; text-decoration: underline; }
.asc-msg-time { font-size: 11px; color: var(--ink-muted); }
.asc-bot-avatar { width: 24px; height: 24px; border-radius: 9999px; display: inline-flex; align-items: center; justify-content: center; background: var(--primary-soft); color: var(--primary); font-size: 11px; font-weight: 700; flex: 0 0 auto; margin-top: 2px; }
.asc-feedback { display: flex; gap: 4px; margin-top: 2px; }
.asc-feedback button { min-width: 40px; min-height: 40px; border-radius: 10px; border: 1px solid transparent; background: transparent; cursor: pointer; color: var(--ink-muted); display: inline-flex; align-items: center; justify-content: center; }
.asc-feedback button[aria-pressed="true"] { border-color: var(--primary); background: var(--primary-soft); color: var(--primary); }
.asc-feedback button:disabled { cursor: default; opacity: 0.75; }
.asc-card { margin-top: 8px; border: 1px solid var(--line); border-radius: 12px; padding: 10px; background: var(--surface); display: flex; flex-direction: column; gap: 8px; font-size: 13px; }
.asc-card-title { font-weight: 600; font-size: 13px; margin: 0; }
.asc-card-row { display: flex; justify-content: space-between; gap: 8px; color: var(--ink-muted); }
.asc-card-row strong { color: var(--ink); font-weight: 600; text-align: right; overflow-wrap: anywhere; }
.asc-nums { font-variant-numeric: tabular-nums; }
.asc-chip-badge { display: inline-flex; align-items: center; padding: 2px 8px; border-radius: 9999px; font-size: 11px; font-weight: 600; background: var(--primary-soft); color: var(--primary); }
.asc-chip-badge[data-warn="true"] { background: var(--surface); border: 1px solid var(--accent); color: var(--ink); }
.asc-steps { list-style: none; display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 4px; padding: 0; margin: 4px 0 0; }
.asc-step { display: flex; flex-direction: column; align-items: center; gap: 4px; text-align: center; font-size: 10px; color: var(--ink-muted); }
.asc-step[data-done="true"] { color: var(--success); font-weight: 600; }
.asc-step-icon { width: 22px; height: 22px; border-radius: 9999px; border: 2px solid var(--line); display: inline-flex; align-items: center; justify-content: center; font-size: 11px; background: var(--surface); }
.asc-step[data-done="true"] .asc-step-icon { border-color: var(--success); background: var(--primary-soft); color: var(--success); }
.asc-products { display: flex; flex-direction: column; gap: 8px; margin-top: 8px; }
.asc-product { display: flex; justify-content: space-between; gap: 8px; align-items: flex-start; padding: 8px; border: 1px solid var(--line); border-radius: 12px; background: var(--surface); }
.asc-product-name { font-weight: 600; font-size: 13px; }
.asc-product-meta { font-size: 12px; color: var(--ink-muted); }
.asc-sources { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 4px; }
.asc-source-btn { min-height: 32px; padding: 4px 10px; font-size: 12px; border-radius: 9999px; border: 1px solid var(--line); background: var(--surface); color: var(--ink); cursor: pointer; }
.asc-source-passage { margin-top: 4px; font-size: 12px; padding: 8px 10px; border-radius: 10px; background: var(--canvas); border: 1px solid var(--line); color: var(--ink); }
.asc-verify { margin-top: 8px; border: 1px solid var(--line); border-radius: 12px; padding: 10px; background: var(--surface); display: flex; flex-direction: column; gap: 8px; }
.asc-field { display: flex; flex-direction: column; gap: 4px; font-size: 12px; color: var(--ink); }
.asc-field input, .asc-field textarea { min-height: 44px; width: 100%; border-radius: 8px; border: 1px solid var(--ink-muted); background: var(--surface); padding: 8px 10px; color: var(--ink); }
.asc-field textarea { min-height: 72px; resize: vertical; }
.asc-error { color: var(--danger); font-size: 12px; margin: 0; }
.asc-btn { min-height: 44px; padding: 8px 14px; border-radius: 8px; border: 1px solid transparent; background: var(--primary); color: var(--primary-ink); font-weight: 600; cursor: pointer; }
.asc-btn:disabled { opacity: 0.55; cursor: not-allowed; }
.asc-btn[data-variant="outline"] { background: var(--surface); color: var(--ink); border-color: var(--ink-muted); }
.asc-btn:focus-visible { outline: 2px solid var(--primary); outline-offset: 2px; }
.asc-composer { display: flex; gap: 8px; padding: 10px 12px calc(10px + env(safe-area-inset-bottom)); border-top: 1px solid var(--line); background: var(--surface); align-items: flex-end; }
.asc-composer textarea { flex: 1; min-height: 44px; max-height: 120px; padding: 10px 12px; border-radius: 12px; border: 1px solid var(--ink-muted); background: var(--surface); color: var(--ink); resize: none; }
.asc-composer textarea:focus-visible { outline: 2px solid var(--primary); outline-offset: 1px; }
.asc-composer .asc-btn { min-width: 44px; }
.asc-typing { display: inline-flex; align-items: center; gap: 4px; padding: 10px 12px; border-radius: 16px; border: 1px solid var(--line); background: var(--surface); }
.asc-typing i { width: 6px; height: 6px; border-radius: 9999px; background: var(--ink-muted); display: inline-block; }
.asc-csat { margin-top: 4px; border: 1px solid var(--line); border-radius: 12px; padding: 12px; background: var(--surface); display: flex; flex-direction: column; gap: 8px; }
.asc-csat fieldset { border: 0; padding: 0; margin: 0; display: flex; gap: 6px; flex-wrap: wrap; }
.asc-csat label { display: inline-flex; align-items: center; justify-content: center; min-width: 44px; min-height: 44px; border-radius: 10px; border: 1px solid var(--line); cursor: pointer; font-weight: 600; }
.asc-csat input { position: absolute; opacity: 0; }
.asc-csat label:has(input:checked) { border-color: var(--primary); background: var(--primary-soft); color: var(--primary); }
.asc-csat label:has(input:focus-visible) { outline: 2px solid var(--primary); outline-offset: 2px; }
.asc-footer { padding: 6px 12px; text-align: center; font-size: 11px; color: var(--ink-muted); background: var(--surface); }
.asc-sr { position: absolute; width: 1px; height: 1px; padding: 0; margin: -1px; overflow: hidden; clip: rect(0, 0, 0, 0); white-space: nowrap; border: 0; }
@media (max-width: 480px) {
  .asc-window { position: fixed; top: 0; left: 0; right: 0; bottom: 0; width: 100vw; height: 100vh; height: 100dvh; max-height: none; border-radius: 0; padding-top: env(safe-area-inset-top); padding-bottom: env(safe-area-inset-bottom); }
  .asc-inline .asc-window { position: absolute; width: 100%; height: 100%; max-height: 100%; }
}
@media (prefers-reduced-motion: reduce) {
  .asc-launcher, .asc-launcher:hover { transition: none; transform: none; }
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
@font-face { font-family: "ASC Plus Jakarta Sans"; src: url("${base}fonts/plus-jakarta-sans-latin-wght-normal.woff2") format("woff2"); font-weight: 200 800; font-display: swap; }
@font-face { font-family: "ASC Anek Bangla"; src: url("${base}fonts/anek-bangla-bengali-400-normal.woff2") format("woff2"); font-weight: 400; font-display: swap; }
@font-face { font-family: "ASC Anek Bangla"; src: url("${base}fonts/anek-bangla-bengali-600-normal.woff2") format("woff2"); font-weight: 600; font-display: swap; }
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
  style.textContent = tokensCss + widgetCss();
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
  let showGreeting = false;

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
      showGreeting = true;
      try {
        sessionStorage.setItem("asc:greeting-shown", "1");
      } catch {
        // ignore
      }
    }, 6000);
  };
  void showGreeting;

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
  launcher.setAttribute("aria-expanded", "false");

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
