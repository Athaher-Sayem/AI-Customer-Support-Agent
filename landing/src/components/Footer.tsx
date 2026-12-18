import { useI18n } from "../lib/i18n";

export default function Footer() {
  const { content, lang } = useI18n();
  return (
    <footer className="border-t border-line bg-surface">
      <div className="mx-auto max-w-6xl px-5 py-10 sm:px-6">
        <div className="flex flex-col gap-6 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <div className="flex items-center gap-2.5">
              <span
                aria-hidden="true"
                className="relative flex h-7 w-7 items-center justify-center rounded-control bg-ink font-display text-sm font-extrabold leading-none text-canvas"
              >
                A
                <span className="absolute -right-0.5 -top-0.5 h-1.5 w-1.5 rounded-xs bg-accent" />
              </span>
              <span className="font-display text-base font-semibold tracking-tight text-ink">{content.brand}</span>
            </div>
            <p className="mt-3 max-w-sm text-sm text-ink-muted">{content.footer.note}</p>
          </div>
          <div className="flex flex-wrap items-center gap-x-6 gap-y-2 text-sm text-ink-muted">
            <a className="underline-offset-4 hover:text-ink hover:underline" href="#pricing">
              {content.nav.pricing}
            </a>
            <a className="underline-offset-4 hover:text-ink hover:underline" href="#book-demo">
              {content.nav.book}
            </a>
            <a className="underline-offset-4 hover:text-ink hover:underline" href={lang === "bn" ? "/?lang=en" : "/?lang=bn"}>
              {content.nav.toggle}
            </a>
          </div>
        </div>
        <p className="mt-8 border-t border-line pt-5 font-mono text-[11px] text-ink-muted">
          © {new Date().getFullYear()} {content.brand}. {content.footer.rights}
        </p>
      </div>
    </footer>
  );
}
