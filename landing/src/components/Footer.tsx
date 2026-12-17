import { useI18n } from "../lib/i18n";

export default function Footer() {
  const { content, lang } = useI18n();
  return (
    <footer className="border-t border-line bg-surface">
      <div className="mx-auto flex max-w-6xl flex-col gap-2 px-4 py-8 text-sm text-ink-muted sm:flex-row sm:items-center sm:justify-between">
        <p>
          © {new Date().getFullYear()} {content.brand}. {content.footer.rights}
        </p>
        <p>
          {content.footer.note} ·{" "}
          <a className="underline hover:text-ink" href="#book-demo">
            {content.nav.book}
          </a>{" "}
          ·{" "}
          <a className="underline hover:text-ink" href={lang === "bn" ? "/?lang=en" : "/?lang=bn"}>
            {content.nav.toggle}
          </a>
        </p>
      </div>
    </footer>
  );
}
