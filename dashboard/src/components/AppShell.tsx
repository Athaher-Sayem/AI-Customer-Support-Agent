import { useCallback, useEffect, useState } from "react";
import { NavLink, Outlet } from "react-router-dom";
import { useTranslation } from "react-i18next";
import {
  BarChart3,
  BookOpen,
  Inbox,
  Lightbulb,
  LogOut,
  MessagesSquare,
  Moon,
  PanelLeftClose,
  PanelLeftOpen,
  Plug,
  Search,
  Settings,
  Sun,
} from "lucide-react";
import { Button } from "@asc/design";
import CommandPalette from "@/components/CommandPalette";
import { useAuth } from "@/lib/auth";
import { useBusiness } from "@/lib/business";
import { setLanguage } from "@/lib/i18n";
import { getStoredTheme, toggleTheme } from "@/lib/theme";

const NAV_ITEMS = [
  { to: "/inbox", labelKey: "inbox", icon: Inbox },
  { to: "/conversations", labelKey: "conversations", icon: MessagesSquare },
  { to: "/knowledge", labelKey: "knowledge", icon: BookOpen },
  { to: "/knowledge-gaps", labelKey: "knowledgeGaps", icon: Lightbulb },
  { to: "/connections", labelKey: "connections", icon: Plug },
  { to: "/analytics", labelKey: "analytics", icon: BarChart3 },
  { to: "/settings", labelKey: "settings", icon: Settings },
];

export default function AppShell() {
  const { t, i18n } = useTranslation();
  const { user, logout } = useAuth();
  const { businesses, businessId, switchBusiness } = useBusiness();
  const [collapsed, setCollapsed] = useState(() => localStorage.getItem("asc.railCollapsed") === "1");
  const [paletteOpen, setPaletteOpen] = useState(false);
  const [theme, setThemeState] = useState(() => getStoredTheme());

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

  const switchLanguage = useCallback(() => {
    void setLanguage(i18n.language === "bn" ? "en" : "bn");
  }, [i18n]);

  return (
    <div className="flex min-h-screen bg-canvas text-ink">
      <aside
        aria-label={t("appName")}
        className={`sticky top-0 flex h-screen shrink-0 flex-col border-r border-line bg-surface px-3 py-4 transition-[width] duration-base ease-brand ${
          collapsed ? "w-16" : "w-64"
        }`}
      >
        <div className="mb-4 flex items-center justify-between gap-2 px-1">
          {!collapsed ? (
            <span className="truncate text-sm font-semibold text-ink">{t("appName")}</span>
          ) : null}
          <button
            type="button"
            onClick={toggleRail}
            aria-label={collapsed ? "Expand navigation" : "Collapse navigation"}
            aria-expanded={!collapsed}
            className="flex h-11 w-11 items-center justify-center rounded-control text-ink-muted hover:bg-primary-soft"
          >
            {collapsed ? (
              <PanelLeftOpen aria-hidden="true" className="h-5 w-5" strokeWidth={1.75} />
            ) : (
              <PanelLeftClose aria-hidden="true" className="h-5 w-5" strokeWidth={1.75} />
            )}
          </button>
        </div>
        <nav className="flex flex-1 flex-col gap-1" aria-label="Main navigation">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const label = t(item.labelKey);
            return (
              <NavLink
                key={item.to}
                to={item.to}
                aria-label={label}
                title={label}
                className={({ isActive }) =>
                  `flex min-h-11 items-center gap-3 rounded-control px-3 py-2 text-base font-medium transition-colors duration-fast ${
                    isActive
                      ? "bg-primary-soft text-primary"
                      : "text-ink-muted hover:bg-primary-soft hover:text-ink"
                  } ${collapsed ? "justify-center px-0" : ""}`
                }
              >
                <Icon aria-hidden="true" className="h-5 w-5 shrink-0" strokeWidth={1.75} />
                {!collapsed ? <span className="truncate">{label}</span> : null}
              </NavLink>
            );
          })}
        </nav>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex flex-wrap items-center gap-2 border-b border-line bg-surface px-4 py-3">
          <label className="sr-only" htmlFor="business-switcher">
            {t("business")}
          </label>
          <select
            id="business-switcher"
            aria-label={t("business")}
            value={businessId ?? ""}
            onChange={(event) => switchBusiness(Number(event.target.value))}
            className="min-h-11 min-w-[10rem] rounded-control border border-ink-muted bg-surface px-3 py-2 text-base text-ink"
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
            className="flex min-h-11 flex-1 items-center gap-2 rounded-control border border-line bg-canvas px-3 py-2 text-left text-sm text-ink-muted hover:border-ink-muted sm:max-w-xs"
            aria-label={`${t("searchCommands")} Ctrl K`}
          >
            <Search aria-hidden="true" className="h-4 w-4" strokeWidth={1.75} />
            <span className="flex-1 truncate">{t("searchCommands")}</span>
            <kbd className="rounded border border-line bg-surface px-1.5 py-0.5 text-xs text-ink-muted">
              Ctrl K
            </kbd>
          </button>

          <div className="ml-auto flex items-center gap-1">
            <Button
              variant="ghost"
              size="sm"
              onClick={switchLanguage}
              aria-label={`${t("toggleLanguage")}: ${i18n.language === "bn" ? "EN" : "বাংলা"}`}
              className="min-w-11 font-semibold"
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
                <Sun aria-hidden="true" className="h-5 w-5" strokeWidth={1.75} />
              ) : (
                <Moon aria-hidden="true" className="h-5 w-5" strokeWidth={1.75} />
              )}
            </Button>
            <div className="hidden items-center gap-2 border-l border-line pl-2 sm:flex">
              <div className="max-w-[10rem] truncate text-sm text-ink-muted">
                {user?.full_name || user?.email}
              </div>
              <Button
                variant="ghost"
                size="icon"
                aria-label={t("logout")}
                title={t("logout")}
                onClick={logout}
              >
                <LogOut aria-hidden="true" className="h-5 w-5" strokeWidth={1.75} />
              </Button>
            </div>
          </div>
        </header>
        <main className="flex-1 px-4 py-6 lg:px-6">
          <Outlet />
        </main>
      </div>
      <CommandPalette open={paletteOpen} onClose={() => setPaletteOpen(false)} />
    </div>
  );
}
