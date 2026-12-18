import { useI18n } from "../lib/i18n";

export default function Nav() {
  const { content, toggleLang, lang } = useI18n();
  return (
    <header className="sticky top-0 z-40 border-b border-line bg-canvas">
      <nav
        aria-label="Main"
        className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-x-6 gap-y-3 px-5 py-3.5 sm:px-6"
      >
        <a href="#top" className="flex items-center gap-2.5 text-ink">
          <span
            aria-hidden="true"
            className="relative flex h-8 w-8 items-center justify-center rounded-control bg-ink font-display text-base font-extrabold leading-none text-canvas"
          >
            A
            <span className="absolute -right-0.5 -top-0.5 h-2 w-2 rounded-xs bg-accent" />
          </span>
          <span className="font-display text-[15px] font-semibold tracking-tight">{content.brand}</span>
        </a>
        <div className="flex flex-wrap items-center gap-x-5 gap-y-2 text-sm">
          <a className="hidden text-ink-muted underline-offset-4 hover:text-ink hover:underline sm:inline" href="#how-it-works">
            {content.nav.how}
          </a>
          <a className="hidden text-ink-muted underline-offset-4 hover:text-ink hover:underline sm:inline" href="#capabilities">
            {content.nav.capabilities}
          </a>
          <a className="hidden text-ink-muted underline-offset-4 hover:text-ink hover:underline sm:inline" href="#pricing">
            {content.nav.pricing}
          </a>
          <a className="hidden text-ink-muted underline-offset-4 hover:text-ink hover:underline md:inline" href="#faq">
            {content.nav.faq}
          </a>
          <button
            type="button"
            className="min-h-11 rounded-control border border-line-strong bg-surface px-3 text-xs font-semibold text-ink transition-colors duration-fast hover:border-ink-muted hover:bg-sunken"
            onClick={toggleLang}
            aria-label={`${content.nav.toggle} — ${lang === "en" ? "Switch to Bangla" : "Switch to English"}`}
          >
            {content.nav.toggle}
          </button>
          <a
            href="#book-demo"
            className="inline-flex min-h-11 items-center rounded-control bg-ink px-4 text-sm font-semibold text-canvas transition-colors duration-fast hover:bg-primary"
          >
            {content.nav.book}
          </a>
        </div>
      </nav>
    </header>
  );
}
