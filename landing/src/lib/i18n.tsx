import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";

import { bn } from "../content/bn";
import { en, type Content } from "../content/en";

export type Lang = "en" | "bn";

type I18nValue = { lang: Lang; content: Content; setLang: (lang: Lang) => void; toggleLang: () => void };

const I18nContext = createContext<I18nValue | null>(null);

function initialLang(): Lang {
  try {
    if (typeof window !== "undefined") {
      const params = new URLSearchParams(window.location.search);
      if (params.get("lang") === "bn") return "bn";
    }
    if (typeof localStorage !== "undefined" && typeof localStorage.getItem === "function") {
      return localStorage.getItem("asc.lang") === "bn" ? "bn" : "en";
    }
  } catch {
    // ignore storage errors
  }
  return "en";
}

export function I18nProvider({ children }: { children: ReactNode }) {
  const [lang, setLangState] = useState<Lang>(initialLang);

  useEffect(() => {
    document.documentElement.lang = lang;
  }, [lang]);

  const setLang = useCallback((next: Lang) => {
    setLangState(next);
    try {
      localStorage.setItem("asc.lang", next);
    } catch {
      // ignore storage failures
    }
  }, []);

  const toggleLang = useCallback(() => setLang(lang === "en" ? "bn" : "en"), [lang, setLang]);

  const value = useMemo(
    () => ({ lang, content: lang === "bn" ? bn : en, setLang, toggleLang }),
    [lang, setLang, toggleLang],
  );
  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
}

export function useI18n(): I18nValue {
  const value = useContext(I18nContext);
  if (!value) throw new Error("useI18n must be used inside I18nProvider");
  return value;
}
