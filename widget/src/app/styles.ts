export const appCss = `
.asc-app-container[hidden] { display: none; }
.asc-window { position: fixed; bottom: 92px; right: 20px; width: 384px; height: 632px; max-height: calc(100vh - 112px); display: flex; flex-direction: column; background: var(--surface); color: var(--ink); border: 1px solid var(--line); border-radius: 14px; box-shadow: var(--shadow-3); overflow: hidden; z-index: 2147483000; }
.asc-window[data-position="left"] { left: 20px; right: auto; }
.asc-inline .asc-window { position: absolute; inset: 0; width: 100%; height: 100%; max-height: 100%; border: 0; border-radius: 0; box-shadow: none; }
.asc-header { display: flex; align-items: center; gap: 10px; padding: 12px 14px; border-bottom: 1px solid var(--line); background: var(--surface); }
.asc-avatar { width: 36px; height: 36px; border-radius: 8px; display: inline-flex; align-items: center; justify-content: center; background: var(--asc-brand, var(--primary)); color: var(--asc-brand-ink, var(--primary-ink)); font-family: "ASC Bricolage", "ASC Anek Bangla", system-ui, sans-serif; font-weight: 700; overflow: hidden; flex: 0 0 auto; }
.asc-avatar img { width: 100%; height: 100%; object-fit: cover; }
.asc-header-meta { min-width: 0; flex: 1; }
.asc-title { margin: 0; font-family: "ASC Bricolage", "ASC Anek Bangla", system-ui, sans-serif; font-size: 15px; font-weight: 600; letter-spacing: -0.02em; line-height: 1.25; color: var(--ink); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.asc-status { display: flex; align-items: center; gap: 6px; margin-top: 2px; font-size: 11px; line-height: 1.3; color: var(--ink-muted); }
.asc-dot { width: 6px; height: 6px; border-radius: 9999px; background: var(--success); flex: 0 0 auto; }
.asc-dot[data-offline="true"] { background: var(--ink-muted); }
.asc-icon-btn { min-width: 44px; min-height: 44px; border: 0; background: transparent; border-radius: 6px; cursor: pointer; display: inline-flex; align-items: center; justify-content: center; color: var(--ink); transition: background-color 140ms ease; }
.asc-icon-btn:hover { background: var(--sunken); }
.asc-icon-btn:focus-visible { outline: 2px solid var(--primary); outline-offset: 2px; }
.asc-lang-btn { font-family: "ASC Mono", ui-monospace, monospace; font-size: 10px; font-weight: 500; padding: 0 8px; letter-spacing: 0.02em; }
.asc-menu { position: absolute; top: 54px; right: 12px; z-index: 2; min-width: 196px; padding: 4px; border-radius: 10px; border: 1px solid var(--line); background: var(--surface-raised); box-shadow: var(--shadow-3); display: flex; flex-direction: column; }
.asc-menu button { min-height: 44px; text-align: left; border: 0; background: transparent; border-radius: 6px; padding: 8px 10px; cursor: pointer; color: var(--ink); font-size: 13px; }
.asc-menu button:hover { background: var(--sunken); }
.asc-messages { flex: 1; overflow-y: auto; padding: 16px 14px 14px; display: flex; flex-direction: column; gap: 14px; background: var(--canvas); }
.asc-messages:focus-visible { outline: 2px solid var(--primary); outline-offset: -2px; }
.asc-banners { padding: 0 12px 8px; display: flex; flex-direction: column; gap: 6px; background: var(--canvas); }
.asc-banner { display: flex; align-items: center; justify-content: space-between; gap: 8px; font-size: 12px; line-height: 1.45; padding: 8px 10px; border-radius: 6px; border-left: 2px solid var(--info); background: var(--info-soft); color: var(--ink); }
.asc-banner[data-kind="info"] { border-left-color: var(--accent); background: var(--accent-soft); }
.asc-banner[data-kind="error"] { border-left-color: var(--danger); background: var(--danger-soft); }
.asc-banner button { min-height: 36px; border: 1px solid var(--line-strong); background: var(--surface); border-radius: 6px; padding: 4px 10px; cursor: pointer; font-size: 12px; font-weight: 500; color: var(--ink); }
.asc-empty { padding: 6px 2px; display: flex; flex-direction: column; gap: 12px; }
.asc-empty h2 { margin: 0; font-family: "ASC Bricolage", "ASC Anek Bangla", system-ui, sans-serif; font-size: 22px; line-height: 1.22; letter-spacing: -0.03em; font-weight: 700; color: var(--ink); }
.asc-empty .asc-product-meta { font-family: "ASC Mono", ui-monospace, monospace; font-size: 10px; letter-spacing: 0.04em; text-transform: uppercase; }
.asc-suggestions { display: flex; flex-direction: column; gap: 6px; }
.asc-chip { min-height: 44px; padding: 10px 12px; border-radius: 6px; border: 1px solid var(--line); background: var(--surface); color: var(--ink); cursor: pointer; font-size: 13px; text-align: left; transition: border-color 140ms ease, background-color 140ms ease; }
.asc-chip:hover { border-color: var(--line-strong); background: var(--sunken); }
.asc-chip:focus-visible { outline: 2px solid var(--primary); outline-offset: 2px; }
.asc-msg { display: flex; flex-direction: column; gap: 3px; max-width: 90%; }
.asc-msg[data-role="customer"] { align-self: flex-end; align-items: flex-end; }
.asc-msg[data-role="bot"], .asc-msg[data-role="agent"] { align-self: flex-start; }
.asc-msg-label { padding-left: 32px; font-family: "ASC Mono", ui-monospace, monospace; font-size: 9px; letter-spacing: 0.06em; text-transform: uppercase; color: var(--ink-muted); max-width: 100%; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.asc-msg-body { display: flex; gap: 8px; align-items: flex-start; min-width: 0; }
.asc-msg[data-role="customer"] .asc-msg-body { flex-direction: row-reverse; }
.asc-msg[data-role="customer"] > div { min-width: 0; }
.asc-msg-content { padding: 10px 12px; border-radius: 12px; border-top-left-radius: 3px; background: var(--surface); color: var(--ink); border: 1px solid var(--line); line-height: 1.55; overflow-wrap: anywhere; }
.asc-msg[data-role="customer"] .asc-msg-content { background: var(--ink); color: var(--canvas); border-color: transparent; border-radius: 12px; border-bottom-right-radius: 3px; }
.asc-msg-content[lang="bn"], .asc-root[lang="bn"] .asc-msg-content { font-family: "ASC Anek Bangla", "ASC Instrument", system-ui, sans-serif; line-height: 1.75; }
.asc-msg-content p { margin: 0 0 6px; }
.asc-msg-content p:last-child { margin-bottom: 0; }
.asc-msg-content ul, .asc-msg-content ol { margin: 4px 0 6px; padding-left: 20px; }
.asc-msg-content a { color: inherit; text-decoration: underline; text-underline-offset: 2px; }
.asc-bot-avatar { width: 24px; height: 24px; border-radius: 6px; display: inline-flex; align-items: center; justify-content: center; background: var(--primary-soft); color: var(--primary); font-family: "ASC Mono", ui-monospace, monospace; font-size: 9px; font-weight: 600; flex: 0 0 auto; margin-top: 2px; }
.asc-feedback { display: flex; gap: 2px; margin-top: 2px; align-items: center; }
.asc-feedback button { min-width: 40px; min-height: 40px; border-radius: 6px; border: 1px solid transparent; background: transparent; cursor: pointer; color: var(--ink-muted); display: inline-flex; align-items: center; justify-content: center; transition: background-color 140ms ease, border-color 140ms ease; }
.asc-feedback button:hover { background: var(--sunken); }
.asc-feedback button[aria-pressed="true"] { border-color: var(--primary); background: var(--primary-soft); color: var(--primary); }
.asc-feedback button:disabled { cursor: default; opacity: 0.72; }
.asc-card { margin-top: 8px; border: 1px solid var(--line); border-radius: 10px; padding: 12px; background: var(--surface); display: flex; flex-direction: column; gap: 6px; font-size: 12.5px; }
.asc-card-title { font-family: "ASC Bricolage", "ASC Anek Bangla", system-ui, sans-serif; font-weight: 600; font-size: 14px; letter-spacing: -0.01em; margin: 0; color: var(--ink); }
.asc-card-row { display: flex; justify-content: space-between; gap: 8px; align-items: baseline; color: var(--ink-muted); }
.asc-card-row + .asc-card-row { border-top: 1px solid var(--line); padding-top: 6px; }
.asc-card-row strong { color: var(--ink); font-weight: 600; text-align: right; overflow-wrap: anywhere; }
.asc-card-row strong.asc-nums { font-family: "ASC Mono", ui-monospace, monospace; font-size: 11px; font-weight: 500; }
.asc-nums { font-variant-numeric: tabular-nums; }
.asc-chip-badge { display: inline-flex; align-items: center; padding: 2px 6px; border-radius: 3px; font-family: "ASC Mono", ui-monospace, monospace; font-size: 9.5px; font-weight: 500; line-height: 1.4; background: var(--success-soft); color: var(--success); border: 1px solid var(--line); }
.asc-chip-badge[data-warn="true"] { background: var(--accent-soft); color: var(--accent-ink); }
.asc-steps { list-style: none; display: grid; grid-template-columns: repeat(5, minmax(0, 1fr)); gap: 4px; padding: 0; margin: 4px 0 0; }
.asc-step { display: flex; flex-direction: column; align-items: center; gap: 4px; text-align: center; font-size: 9.5px; line-height: 1.3; color: var(--ink-muted); }
.asc-step[data-done="true"] { color: var(--success); font-weight: 600; }
.asc-step-icon { width: 22px; height: 22px; border-radius: 6px; border: 1px solid var(--line-strong); display: inline-flex; align-items: center; justify-content: center; font-family: "ASC Mono", ui-monospace, monospace; font-size: 9px; background: var(--canvas); }
.asc-step[data-done="true"] .asc-step-icon { border-color: var(--success); background: var(--success-soft); color: var(--success); }
.asc-products { display: flex; flex-direction: column; margin-top: 8px; border-top: 1px solid var(--line); }
.asc-product { display: flex; justify-content: space-between; gap: 8px; align-items: flex-start; padding: 9px 0; border-bottom: 1px solid var(--line); background: transparent; }
.asc-product:last-child { border-bottom: 0; padding-bottom: 0; }
.asc-product-name { font-weight: 600; font-size: 13px; color: var(--ink); }
.asc-product-meta { font-size: 12px; color: var(--ink-muted); }
.asc-sources { display: flex; flex-wrap: wrap; gap: 5px; margin-top: 6px; }
.asc-source-btn { min-height: 34px; padding: 4px 9px; font-family: "ASC Mono", ui-monospace, monospace; font-size: 10px; border-radius: 4px; border: 1px solid var(--line); background: var(--canvas); color: var(--ink); cursor: pointer; }
.asc-source-btn:hover { border-color: var(--line-strong); background: var(--sunken); }
.asc-source-btn:focus-visible { outline: 2px solid var(--primary); outline-offset: 2px; }
.asc-source-passage { margin-top: 4px; font-size: 12px; line-height: 1.55; padding: 8px 10px; border-radius: 4px; background: var(--surface); border: 1px solid var(--line); border-left: 2px solid var(--accent); color: var(--ink); }
.asc-verify { margin-top: 8px; border: 1px solid var(--line); border-radius: 10px; padding: 12px; background: var(--canvas); display: flex; flex-direction: column; gap: 8px; }
.asc-field { display: flex; flex-direction: column; gap: 4px; font-size: 11px; font-weight: 500; color: var(--ink-muted); }
.asc-field input, .asc-field textarea { min-height: 44px; width: 100%; border-radius: 6px; border: 1px solid var(--line-strong); background: var(--surface); padding: 8px 10px; color: var(--ink); font-size: 13px; font-weight: 400; }
.asc-field textarea { min-height: 72px; resize: vertical; }
.asc-field input:focus-visible, .asc-field textarea:focus-visible { outline: 2px solid var(--primary); outline-offset: 0; border-color: var(--primary); }
.asc-error { color: var(--danger); font-size: 12px; margin: 0; }
.asc-btn { min-height: 44px; padding: 8px 14px; border-radius: 6px; border: 1px solid transparent; background: var(--asc-brand, var(--primary)); color: var(--asc-brand-ink, var(--primary-ink)); font-weight: 600; font-size: 13px; cursor: pointer; transition: opacity 140ms ease; }
.asc-btn:hover { opacity: 0.92; }
.asc-btn:disabled { opacity: 0.5; cursor: not-allowed; }
.asc-btn[data-variant="outline"] { background: var(--surface); color: var(--ink); border-color: var(--line-strong); }
.asc-btn:focus-visible { outline: 2px solid var(--primary); outline-offset: 2px; }
.asc-composer { display: flex; gap: 8px; padding: 10px 12px calc(10px + env(safe-area-inset-bottom)); border-top: 1px solid var(--line); background: var(--surface); align-items: flex-end; }
.asc-composer textarea { flex: 1; min-height: 44px; max-height: 120px; padding: 10px 12px; border-radius: 8px; border: 1px solid var(--line-strong); background: var(--canvas); color: var(--ink); resize: none; font-size: 14px; line-height: 1.45; }
.asc-composer textarea::placeholder { color: var(--ink-muted); }
.asc-composer textarea:focus-visible { outline: 2px solid var(--primary); outline-offset: -1px; border-color: var(--primary); }
.asc-composer .asc-btn { min-width: 44px; padding: 0; display: inline-flex; align-items: center; justify-content: center; }
.asc-typing { display: inline-flex; align-items: center; gap: 4px; padding: 11px 12px; border-radius: 12px; border-top-left-radius: 3px; border: 1px solid var(--line); background: var(--surface); }
.asc-typing i { width: 4px; height: 4px; border-radius: 9999px; background: var(--ink-muted); display: inline-block; }
.asc-csat { margin-top: 4px; border: 1px solid var(--line); border-radius: 10px; padding: 12px; background: var(--surface); display: flex; flex-direction: column; gap: 8px; }
.asc-csat fieldset { border: 0; padding: 0; margin: 0; display: flex; gap: 6px; flex-wrap: wrap; }
.asc-csat label { display: inline-flex; align-items: center; justify-content: center; min-width: 44px; min-height: 44px; border-radius: 6px; border: 1px solid var(--line-strong); cursor: pointer; font-weight: 600; font-size: 13px; font-family: "ASC Mono", ui-monospace, monospace; }
.asc-csat input { position: absolute; opacity: 0; }
.asc-csat label:has(input:checked) { border-color: var(--primary); background: var(--primary-soft); color: var(--primary); }
.asc-csat label:has(input:focus-visible) { outline: 2px solid var(--primary); outline-offset: 2px; }
.asc-footer { padding: 7px 12px; text-align: center; font-family: "ASC Mono", ui-monospace, monospace; font-size: 9px; letter-spacing: 0.02em; color: var(--ink-muted); background: var(--surface); border-top: 1px solid var(--line); }
.asc-sr { position: absolute; width: 1px; height: 1px; padding: 0; margin: -1px; overflow: hidden; clip: rect(0, 0, 0, 0); white-space: nowrap; border: 0; }
@media (max-width: 480px) {
  .asc-window { position: fixed; top: 0; left: 0; right: 0; bottom: 0; width: 100vw; height: 100vh; height: 100dvh; max-height: none; border-radius: 0; border: 0; padding-top: env(safe-area-inset-top); padding-bottom: env(safe-area-inset-bottom); }
  .asc-inline .asc-window { position: absolute; width: 100%; height: 100%; max-height: 100%; }
}
@media (prefers-reduced-motion: reduce) {
  .asc-app-container *, .asc-app-container *::before, .asc-app-container *::after { animation-duration: 0.001ms !important; transition-duration: 0.001ms !important; }
}
`;

function minified(css: string): string {
  return css
    .replace(/\/\*[\s\S]*?\*\//g, "")
    .replace(/\s+/g, " ")
    .replace(/\s*([{}:;,>])\s*/g, "$1")
    .trim();
}

const minifiedAppCss = minified(appCss);

export function injectAppStyles(container: HTMLElement): void {
  const root = container.getRootNode();
  if (typeof ShadowRoot !== "undefined" && root instanceof ShadowRoot) {
    if (root.querySelector("style[data-asc-app]")) return;
    const style = document.createElement("style");
    style.dataset.ascApp = "true";
    style.textContent = minifiedAppCss;
    root.appendChild(style);
  }
}
