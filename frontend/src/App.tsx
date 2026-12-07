import { useEffect, useState, type MouseEvent } from "react";
import {
  BarcodeScreen,
  CardScreen,
  ReviewScreen,
  ScanScreen,
} from "./design/RfScreens";
import {
  AccountScreen,
  AnalyticsScreen,
  BuilderScreen,
  EditorScreen,
  GalleryScreen,
  HelpScreen,
  LabScreen,
  LandingScreen,
  screenFromPath,
} from "./design/screens";
import { useTheme } from "./design/theme";
import { useI18n } from "./i18n/I18nProvider";

type Health = "unknown" | "ok" | "down";

const LINKS = [
  ["", "nav.landing"],
  ["/editor", "nav.editor"],
  ["/lab", "nav.lab"],
  ["/account", "nav.account"],
  ["/builder", "nav.builder"],
  ["/analytics", "nav.analytics"],
  ["/help", "nav.help"],
  ["/gallery", "nav.gallery"],
  ["/scan", "nav.scan"],
  ["/barcode", "nav.barcode"],
  ["/card", "nav.card"],
  ["/reviews", "nav.reviews"],
] as const;

function usePath(): string {
  const [path, setPath] = useState(() => window.location.pathname);
  useEffect(() => {
    const sync = () => setPath(window.location.pathname);
    window.addEventListener("popstate", sync);
    return () => window.removeEventListener("popstate", sync);
  }, []);
  return path;
}

export function App() {
  const { locale, setLocale, t } = useI18n();
  const { theme, setTheme } = useTheme();
  const path = usePath();
  const screen = screenFromPath(path);
  const [health, setHealth] = useState<Health>("unknown");

  useEffect(() => {
    document.title = t("app.title");
  }, [t]);

  useEffect(() => {
    const controller = new AbortController();
    fetch("/healthz", { signal: controller.signal })
      .then((response) => {
        if (!response.ok) {
          throw new Error("health");
        }
        return response.json() as Promise<{ status?: string }>;
      })
      .then((body) => setHealth(body.status === "ok" ? "ok" : "down"))
      .catch((error: unknown) => {
        if (error instanceof DOMException && error.name === "AbortError") {
          return;
        }
        setHealth("down");
      });
    return () => controller.abort();
  }, []);

  const healthText =
    health === "ok"
      ? t("app.healthOk")
      : health === "down"
        ? t("app.healthDown")
        : t("app.healthUnknown");

  function go(event: MouseEvent<HTMLAnchorElement>, href: string) {
    if (
      event.metaKey ||
      event.ctrlKey ||
      event.shiftKey ||
      event.altKey ||
      event.button !== 0
    ) {
      return;
    }
    event.preventDefault();
    window.history.pushState({}, "", href);
    window.dispatchEvent(new PopStateEvent("popstate"));
  }

  return (
    <div className="app-shell">
      <header className="app-bar">
        <a href="/">{t("app.home")}</a>
        <nav className="app-nav" aria-label={t("nav.label")}>
          {LINKS.map(([suffix, key]) => {
            const href = `/app${suffix}`;
            const current = screenFromPath(href) === screen;
            return (
              <a
                key={key}
                href={href}
                aria-current={current ? "page" : undefined}
                onClick={(event) => go(event, href)}
              >
                {t(key)}
              </a>
            );
          })}
        </nav>
        <div className="cluster" role="group" aria-label={t("theme.label")}>
          <button
            type="button"
            className="btn"
            aria-pressed={theme === "blueprint"}
            onClick={() => setTheme("blueprint")}
          >
            {t("theme.blueprint")}
          </button>
          <button
            type="button"
            className="btn"
            aria-pressed={theme === "paper"}
            onClick={() => setTheme("paper")}
          >
            {t("theme.paper")}
          </button>
          <button
            type="button"
            className="btn"
            aria-pressed={theme === "scan"}
            onClick={() => setTheme("scan")}
          >
            {t("theme.scan")}
          </button>
        </div>
        <div
          className="cluster"
          role="group"
          aria-label={t("app.languageLabel")}
        >
          <button
            type="button"
            className="btn"
            aria-pressed={locale === "ru"}
            onClick={() => setLocale("ru")}
          >
            {t("app.languageRu")}
          </button>
          <button
            type="button"
            className="btn"
            aria-pressed={locale === "en"}
            onClick={() => setLocale("en")}
          >
            {t("app.languageEn")}
          </button>
        </div>
        <p>
          {t("app.healthLabel")}: {healthText}
        </p>
      </header>
      <main className="screen">
        {screen === "landing" ? <LandingScreen /> : null}
        {screen === "editor" ? <EditorScreen /> : null}
        {screen === "lab" ? <LabScreen /> : null}
        {screen === "account" ? <AccountScreen /> : null}
        {screen === "builder" ? <BuilderScreen /> : null}
        {screen === "analytics" ? <AnalyticsScreen /> : null}
        {screen === "help" ? <HelpScreen /> : null}
        {screen === "gallery" ? <GalleryScreen /> : null}
        {screen === "scan" ? <ScanScreen /> : null}
        {screen === "barcode" ? <BarcodeScreen /> : null}
        {screen === "card" ? <CardScreen /> : null}
        {screen === "reviews" ? <ReviewScreen /> : null}
      </main>
    </div>
  );
}
