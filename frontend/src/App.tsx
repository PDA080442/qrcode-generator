import { useEffect, useState } from "react";
import { loadPixiEngine, loadThreeEngine } from "./engines/load";
import { useI18n } from "./i18n/I18nProvider";

type Health = "unknown" | "ok" | "down";
type Engines = "idle" | "ready";

function apiBase(): string {
  return (import.meta.env.VITE_API_BASE_URL ?? "").replace(/\/$/, "");
}

export function App() {
  const { locale, setLocale, t } = useI18n();
  const [health, setHealth] = useState<Health>("unknown");
  const [engines, setEngines] = useState<Engines>("idle");

  useEffect(() => {
    document.title = t("app.title");
  }, [t]);

  useEffect(() => {
    const controller = new AbortController();
    fetch(`${apiBase()}/healthz`, { signal: controller.signal })
      .then((response) => {
        if (!response.ok) {
          throw new Error("health");
        }
        return response.json() as Promise<{ status?: string }>;
      })
      .then((body) => {
        setHealth(body.status === "ok" ? "ok" : "down");
      })
      .catch((error: unknown) => {
        if (error instanceof DOMException && error.name === "AbortError") {
          return;
        }
        setHealth("down");
      });
    return () => controller.abort();
  }, []);

  async function loadEngines() {
    const [three, pixi] = await Promise.all([
      loadThreeEngine(),
      loadPixiEngine(),
    ]);
    if (three.chunkMarker.length > 0 && pixi.chunkMarker.length > 0) {
      setEngines("ready");
    }
  }

  const healthText =
    health === "ok"
      ? t("app.healthOk")
      : health === "down"
        ? t("app.healthDown")
        : t("app.healthUnknown");

  return (
    <main>
      <p>
        <a href={`/?lang=${locale}`}>{t("app.home")}</a>
      </p>
      <h1>{t("app.title")}</h1>
      <p>{t("app.workingName")}</p>
      <p>{t("app.skeleton")}</p>
      <section>
        <h2>{t("app.healthLabel")}</h2>
        <p>{healthText}</p>
      </section>
      <section>
        <h2>{t("app.languageLabel")}</h2>
        <button
          type="button"
          aria-pressed={locale === "ru"}
          onClick={() => setLocale("ru")}
        >
          {t("app.languageRu")}
        </button>
        <button
          type="button"
          aria-pressed={locale === "en"}
          onClick={() => setLocale("en")}
        >
          {t("app.languageEn")}
        </button>
      </section>
      <section>
        <h2>{t("app.enginesLabel")}</h2>
        <p>{t("app.enginesHint")}</p>
        <button type="button" onClick={() => void loadEngines()}>
          {t("app.enginesLoad")}
        </button>
        <p>
          {engines === "ready" ? t("app.enginesThree") : t("app.enginesIdle")}
        </p>
        {engines === "ready" ? <p>{t("app.enginesPixi")}</p> : null}
      </section>
      <nav>
        <a href={`/legal/privacy/?lang=${locale}`}>{t("app.privacy")}</a>
        <a href={`/legal/offer/?lang=${locale}`}>{t("app.offer")}</a>
      </nav>
    </main>
  );
}
