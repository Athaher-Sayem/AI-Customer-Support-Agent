import { useCallback, useEffect, useRef, useState } from "react";
import { NavLink, Outlet, useLocation } from "react-router-dom";
import { useTranslation } from "react-i18next";
import {
  BarChart3,
  BookOpen,
  Inbox,
  Lightbulb,
  LogOut,
  Menu,
  MessagesSquare,
  Moon,
  PanelLeftClose,
  PanelLeftOpen,
  Plug,
  Search,
  Settings,
  Sun,
  X,
} from "lucide-react";
import { Button, Kbd } from "@asc/design";
import CommandPalette from "@/components/CommandPalette";
import { useAuth } from "@/lib/auth";
import { useBusiness } from "@/lib/business";
import { setLanguage } from "@/lib/i18n";
import { getStoredTheme, toggleTheme } from "@/lib/theme";

const NAV_GROUPS = [
  {
    titleKey: "navDesk",
    items: [
      { to: "/inbox", labelKey: "inbox", icon: Inbox },
      { to: "/conversations", labelKey: "conversations", icon: MessagesSquare },
    ],
  },
  {
    titleKey: "navKnowledge",
    items: [
      { to: "/knowledge", labelKey: "knowledge", icon: BookOpen },
      { to: "/knowledge-gaps", labelKey: "knowledgeGaps", icon: Lightbulb },
      { to: "/connections", labelKey: "connections", icon: Plug },
    ],
  },
  {
    titleKey: "navSystem",
    items: [
      { to: "/analytics", labelKey: "analytics", icon: BarChart3 },
      { to: "/settings", labelKey: "settings", icon: Settings },
    ],
  },
];

function BrandMark() {
  return (
    <span
      aria-hidden="true"
      className="relative flex h-8 w-8 shrink-0 items-center justify-center rounded-control bg-ink font-display text-base font-extrabold leading-none text-canvas"
    >
      A
      <span className="absolute -right-0.5 -top-0.5 h-2 w-2 rounded-xs bg-accent" />
    </span>
  );
}

export default function AppShell() {
  const { t, i18n } = useTranslation();
  const { user, logout } = useAuth();
  const { businesses, businessId, switchBusiness } = useBusiness();
  const location = useLocation();
  const [collapsed, setCollapsed] = useState(() => localStorage.getItem("asc.railCollapsed") === "1");
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [theme, setThemeState] = useState(() => getStoredTheme());
  const mobileCloseRef = useRef<HTMLButtonElement>(null);

  const toggleRail = () => {
    setCollapsed((previous) => {
      const next = !previous;
      localStorage.setItem("asc.railCollapsed", next ? "1" : "0");
      return next;
    });
  };

  useEffect(() => {
    const handler = (event: KeyboardEvent) => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
        event.preventDefault();
        setPaletteOpen((value) => !value);
      }
    };
    window.addEventListener("keydown", handler);
    return () => window.removeEventListener("keydown", handler);
  }, []);

  useEffect(() => {
    setMobileNavOpen(false);
  }, [location.pathname]);

  useEffect(() => {
    if (!mobileNavOpen) return;
    const previousActive = document.activeElement as HTMLElement | null;
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    mobileCloseRef.current?.focus();
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        event.preventDefault();
        setMobileNavOpen(false);
      }
    };
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.body.style.overflow = previousOverflow;
      document.removeEventListener("keydown", onKeyDown);
      previousActive?.focus?.();
    };
  }, [mobileNavOpen]);

  const switchLanguage = useCallback(() => {
    void setLanguage(i18n.language === "bn" ? "en" : "bn");
  }, [i18n]);

  const displayName = user?.full_name || user?.email || "";
  const initials = (displayName || "A").trim().charAt(0).toUpperCase();
  const statusText = `${i18n.language === "bn" ? "বাংলা" : "EN"} · ${theme === "dark" ? "dark" : "light"}`;

  const renderNavGroups = (compact: boolean, onNavigate?: () => void) =>
    NAV_GROUPS.map((group) => (
      <div key={group.titleKey} className="space-y-1">
        {!compact ? (
          <p className="px-2.5 pb-1 font-mono text-[10px] font-medium tracking-[0.08em] text-ink-muted">
            {t(group.titleKey)}
          </p>
        ) : group.titleKey === "navKnowledge" ? (
          <div className="mx-auto mb-2 h-px w-7 bg-line" aria-hidden="true" />
        ) : null}
        {group.items.map((item) => {
          const Icon = item.icon;
          const label = t(item.labelKey);
          return (
            <NavLink
              key={item.to}
              to={item.to}
              aria-label={label}
              title={label}
              onClick={onNavigate}
              className={({ isActive }) =>
                `group relative flex min-h-11 items-center gap-3 rounded-control px-2.5 text-sm font-medium transition-colors duration-fast ${
                  isActive
                    ? "bg-ink text-canvas"
                    : "text-ink-muted hover:bg-sunken hover:text-ink"
                } ${compact ? "justify-center px-0" : ""}`
              }
            >
              {({ isActive }) => (
                <>
                  <Icon aria-hidden="true" className="h-[18px] w-[18px] shrink-0" strokeWidth={1.75} />
                  {!compact ? <span className="truncate">{label}</span> : null}
                  {isActive && !compact ? (
                    <span aria-hidden="true" className="ml-auto h-1.5 w-1.5 rounded-full bg-accent" />
                  ) : null}
                </>
              )}
            </NavLink>
          );
        })}
      </div>
    ));

  return (
    <div className="flex min-h-screen bg-canvas text-ink">
      <aside
        aria-label={t("appName")}
        className={`sticky top-0 hidden h-screen shrink-0 flex-col border-r border-line bg-surface transition-[width] duration-base ease-brand lg:flex ${
          collapsed ? "w-[68px]" : "w-[244px]"
        }`}
      >
        <div
          className={`flex min-h-16 items-center gap-2.5 border-b border-line px-4 ${
            collapsed ? "justify-center px-0" : ""
          }`}
        >
          <BrandMark />
          {!collapsed ? (
            <span className="min-w-0 flex-1 font-display text-[15px] font-semibold leading-[1.15] tracking-tight text-ink">
              {t("appName")}
            </span>
          ) : null}
          {!collapsed ? (
            <button
              type="button"
              onClick={toggleRail}
              aria-label="Collapse navigation"
              aria-expanded={!collapsed}
              className="flex h-11 w-11 shrink-0 items-center justify-center rounded-control text-ink-muted transition-colors duration-fast hover:bg-sunken hover:text-ink"
            >
              <PanelLeftClose aria-hidden="true" className="h-[18px] w-[18px]" strokeWidth={1.75} />
            </button>
          ) : null}
        </div>

        {collapsed ? (
          <div className="flex justify-center border-b border-line py-1.5">
            <button
              type="button"
              onClick={toggleRail}
              aria-label="Expand navigation"
              aria-expanded={!collapsed}
              className="flex h-11 w-11 items-center justify-center rounded-control text-ink-muted transition-colors duration-fast hover:bg-sunken hover:text-ink"
            >
              <PanelLeftOpen aria-hidden="true" className="h-[18px] w-[18px]" strokeWidth={1.75} />
            </button>
          </div>
        ) : null}

        <nav className="flex flex-1 flex-col gap-5 overflow-y-auto px-3 py-4" aria-label="Main navigation">
          {renderNavGroups(collapsed)}
        </nav>

        {!collapsed ? (
          <div className="border-t border-line px-4 py-4">
            <p className="font-mono text-[10px] leading-relaxed text-ink-muted">
              {t("appName")}
              <br />
              <span>{statusText}</span>
            </p>
          </div>
        ) : null}
      </aside>

      {mobileNavOpen ? (
        <div
          className="fixed inset-0 z-50 lg:hidden"
          role="dialog"
          aria-modal="true"
          aria-label={t("appName")}
        >
          <div
            className="absolute inset-0 animate-fade-in bg-[var(--overlay)]"
            onClick={() => setMobileNavOpen(false)}
            aria-hidden="true"
          />
          <aside
            id="mobile-nav"
            className="relative z-10 flex h-full w-[280px] max-w-[85vw] flex-col border-r border-line bg-surface shadow-elev3"
          >
            <div className="flex min-h-16 items-center gap-2.5 border-b border-line px-4">
              <BrandMark />
              <span className="min-w-0 flex-1 font-display text-[15px] font-semibold leading-[1.15] tracking-tight text-ink">
                {t("appName")}
              </span>
              <button
                ref={mobileCloseRef}
                type="button"
                onClick={() => setMobileNavOpen(false)}
                aria-label={t("navClose")}
                className="flex h-11 w-11 shrink-0 items-center justify-center rounded-control text-ink-muted transition-colors duration-fast hover:bg-sunken hover:text-ink"
              >
                <X aria-hidden="true" className="h-[18px] w-[18px]" strokeWidth={1.75} />
              </button>
            </div>
            <nav className="flex flex-1 flex-col gap-5 overflow-y-auto px-3 py-4" aria-label="Main navigation">
              {renderNavGroups(false, () => setMobileNavOpen(false))}
            </nav>
            <div className="border-t border-line px-4 py-4">
              <p className="font-mono text-[10px] leading-relaxed text-ink-muted">
                {t("appName")}
                <br />
                <span>{statusText}</span>
              </p>
            </div>
          </aside>
        </div>
      ) : null}

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex min-h-16 flex-wrap items-center gap-2 border-b border-line bg-canvas px-3 py-2 sm:px-4 lg:px-8">
          <button
            type="button"
            onClick={() => setMobileNavOpen(true)}
            aria-label={t("navOpen")}
            aria-controls="mobile-nav"
            aria-expanded={mobileNavOpen}
            className="flex h-11 w-11 shrink-0 items-center justify-center rounded-control text-ink transition-colors duration-fast hover:bg-sunken lg:hidden"
          >
            <Menu aria-hidden="true" className="h-5 w-5" strokeWidth={1.75} />
          </button>

          <label className="sr-only" htmlFor="business-switcher">
            {t("business")}
          </label>
          <select
            id="business-switcher"
            aria-label={t("business")}
            value={businessId ?? ""}
            onChange={(event) => switchBusiness(Number(event.target.value))}
            className="min-h-10 w-[7.25rem] min-w-0 shrink rounded-control border border-line bg-surface px-2.5 pr-6 text-sm font-medium text-ink transition-colors duration-fast hover:border-line-strong focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2 focus-visible:ring-offset-canvas sm:w-auto sm:max-w-[11rem] sm:px-3 sm:pr-7"
          >
            {businesses.length === 0 ? <option value="">—</option> : null}
            {businesses.map((business) => (
              <option key={business.id} value={business.id}>
                {business.name}
              </option>
            ))}
          </select>

          <button
            type="button"
            onClick={() => setPaletteOpen(true)}
            className="flex min-h-10 min-w-0 flex-1 items-center gap-2 rounded-control border border-line bg-surface px-3 text-left text-sm text-ink-muted transition-colors duration-fast hover:border-line-strong hover:text-ink sm:max-w-sm"
            aria-label={`${t("searchCommands")} Ctrl K`}
          >
            <Search aria-hidden="true" className="h-4 w-4 shrink-0" strokeWidth={1.75} />
            <span className="min-w-0 flex-1 truncate">{t("searchCommands")}</span>
            <span className="hidden sm:inline-flex">
              <Kbd>Ctrl K</Kbd>
            </span>
          </button>

          <div className="ml-auto flex items-center gap-0.5">
            <Button
              variant="ghost"
              size="sm"
              onClick={switchLanguage}
              aria-label={`${t("toggleLanguage")}: ${i18n.language === "bn" ? "EN" : "বাংলা"}`}
              className="min-w-11 px-2 font-semibold"
            >
              {i18n.language === "bn" ? "EN" : "বাংলা"}
            </Button>
            <Button
              variant="ghost"
              size="icon"
              aria-label={t("toggleTheme")}
              onClick={() => setThemeState(toggleTheme())}
            >
              {theme === "dark" ? (
                <Sun aria-hidden="true" className="h-[18px] w-[18px]" strokeWidth={1.75} />
              ) : (
                <Moon aria-hidden="true" className="h-[18px] w-[18px]" strokeWidth={1.75} />
              )}
            </Button>
            <div className="ml-1 flex items-center gap-1 border-l border-line pl-1 sm:ml-2 sm:gap-2 sm:pl-3">
              <span
                aria-hidden="true"
                className="hidden h-8 w-8 items-center justify-center rounded-full border border-line bg-surface font-mono text-[11px] font-semibold text-ink sm:flex"
              >
                {initials}
              </span>
              <span className="hidden max-w-[9rem] truncate text-sm text-ink-muted md:inline">{displayName}</span>
              <Button
                variant="ghost"
                size="icon"
                aria-label={t("logout")}
                title={t("logout")}
                onClick={logout}
              >
                <LogOut aria-hidden="true" className="h-[18px] w-[18px]" strokeWidth={1.75} />
              </Button>
            </div>
          </div>
        </header>
        <main className="flex-1 px-4 py-6 lg:px-8 lg:py-8">
          <Outlet />
        </main>
      </div>
      <CommandPalette open={paletteOpen} onClose={() => setPaletteOpen(false)} />
    </div>
  );
}
