import { createContext, ReactNode, useContext, useEffect, useState } from "react";
import { es } from "./dict/es";

export type Lang = "es" | "en";

// Spanish is the default and the fallback, so it ships in the main bundle. English loads on demand.
export type Key = keyof typeof es;
type Dict = Record<Key, string>;
const loaded: Partial<Record<Lang, Dict>> = { es };
const loading: Partial<Record<Lang, Promise<Dict>>> = {};

function loadDict(lang: Lang): Promise<Dict> {
  if (loaded[lang]) return Promise.resolve(loaded[lang] as Dict);
  loading[lang] ??= import("./dict/en").then((m) => {
    loaded[lang] = m.en;
    return m.en;
  });
  return loading[lang] as Promise<Dict>;
}

type Ctx = { lang: Lang; setLang: (l: Lang) => void; t: (k: Key) => string };
const I18n = createContext<Ctx>(null as unknown as Ctx);

export function I18nProvider({ children }: { children: ReactNode }) {
  const [lang, setLang] = useState<Lang>(() => {
    try {
      return (localStorage.getItem("lang") as Lang) || "es";
    } catch {
      return "es";
    }
  });
  // Bumped when a dictionary finishes loading, so every screen re-renders with the new language.
  const [, setReady] = useState(0);
  useEffect(() => {
    document.documentElement.lang = lang;
    try {
      localStorage.setItem("lang", lang);
    } catch {
      /* storage unavailable */
    }
    if (!loaded[lang]) void loadDict(lang).then(() => setReady((n) => n + 1));
  }, [lang]);
  // While English is loading, Spanish is shown rather than raw keys.
  const t = (k: Key) => (loaded[lang] ?? es)[k] ?? k;
  return <I18n.Provider value={{ lang, setLang, t }}>{children}</I18n.Provider>;
}

export const useI18n = () => useContext(I18n);
