import { useI18n } from "../lib/i18n";

export default function Nav() {
  const { content, toggleLang, lang } = useI18n();
  return (
    <header className="sticky top-0 z-40 border-b border-line bg-surface/95 backdrop-blur">
      <nav
        aria-label="Main"
        className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-3"
      >
        <a href="#top" className="text-base font-bold text-ink">
          {content.brand}
        </a>
        <div className="flex flex-wrap items-center gap-x-4 gap-y-2 text-sm">
          <a className="hidden text-ink-muted hover:text-ink sm:inline" href="#how-it-works">
            {content.nav.how}
          </a>
          <a className="hidden text-ink-muted hover:text-ink sm:inline" href="#capabilities">
            {content.nav.capabilities}
          </a>
          <a className="hidden text-ink-muted hover:text-ink sm:inline" href="#pricing">
            {content.nav.pricing}
          </a>
          <a className="hidden text-ink-muted hover:text-ink md:inline" href="#faq">
            {content.nav.faq}
          </a>
          <button
            type="button"
            className="min-h-11 rounded-control border border-ink-muted px-3 text-sm font-medium text-ink hover:bg-primary-soft"
            onClick={toggleLang}
            aria-label={lang === "en" ? "Switch to Bangla" : "Switch to English"}
          >
            {content.nav.toggle}
          </button>
          <a
            href="#book-demo"
            className="inline-flex min-h-11 items-center rounded-control bg-primary px-4 text-sm font-semibold text-primary-ink"
          >
            {content.nav.book}
          </a>
        </div>
      </nav>
    </header>
  );
}
