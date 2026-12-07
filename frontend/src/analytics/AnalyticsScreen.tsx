import { useEffect, useState } from "react";

import { api, loadSession } from "../account/api";
import { Button, SelectField, StatusBlock, TextField } from "../design/ui";
import { useI18n } from "../i18n/I18nProvider";

type Bucket = { name: string; total: number };
type Pack = {
  total: number;
  unique: number;
  hours: number[];
  devices: Bucket[];
  geo: Bucket[];
  sources: Bucket[];
  series: { day: string; total: number }[];
  top: { ident: string; total: number }[];
};

type Summary = {
  collection: boolean;
  scans: Pack;
  clicks: Pack;
  showcase: number;
};

const EMPTY: Pack = {
  total: 0,
  unique: 0,
  hours: [],
  devices: [],
  geo: [],
  sources: [],
  series: [],
  top: [],
};

export function AnalyticsScreen() {
  const { t } = useI18n();
  const [ready, setReady] = useState(false);
  const [authed, setAuthed] = useState(false);
  const [summary, setSummary] = useState<Summary | null>(null);
  const [digest, setDigest] = useState("off");
  const [alertMin, setAlertMin] = useState("0");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    let live = true;
    void loadSession()
      .then(async (session) => {
        if (!live) return;
        setAuthed(session.authenticated);
        setReady(true);
        if (!session.authenticated) return;
        const response = await api("/api/v1/analytics/summary");
        if (response.ok && live) {
          setSummary((await response.json()) as Summary);
        }
        const prefs = await api("/api/v1/analytics/notify");
        if (prefs.ok && live) {
          const body = (await prefs.json()) as {
            digest: string;
            alertMin: number;
          };
          setDigest(body.digest);
          setAlertMin(String(body.alertMin));
        }
      })
      .catch(() => {
        if (live) setReady(true);
      });
    return () => {
      live = false;
    };
  }, []);

  async function saveNotify() {
    const response = await api("/api/v1/analytics/notify", {
      method: "POST",
      body: JSON.stringify({ digest, alertMin: Number(alertMin) || 0 }),
    });
    setNotice(response.ok ? t("analytics.saved") : "");
  }

  const scans = summary?.scans ?? EMPTY;
  const clicks = summary?.clicks ?? EMPTY;
  const paused = !summary || summary.collection === false;

  return (
    <div className="stack">
      <h1>{t("analytics.title")}</h1>
      {paused ? <p>{t("analytics.paused")}</p> : null}
      <p>{t("analytics.consentNote")}</p>
      <p>
        <a href="/help/#unique">{t("analytics.method")}</a>
        {" · "}
        <a href="/legal/privacy/">{t("account.legalPrivacy")}</a>
      </p>
      {ready && !authed ? <p>{t("analytics.needLogin")}</p> : null}
      {paused ? (
        <StatusBlock kind="empty" title={t("analytics.empty")} />
      ) : (
        <>
          <p>
            {t("analytics.scans")} {t("analytics.total")} {scans.total}{" "}
            {t("analytics.unique")} {scans.unique}
          </p>
          <p>
            {t("analytics.clicks")} {t("analytics.total")} {clicks.total}{" "}
            {t("analytics.unique")} {clicks.unique}
          </p>
          <p>
            {t("analytics.showcase")} {summary?.showcase ?? 0}
          </p>
          <div
            className="chart-frame"
            role="img"
            aria-label={t("analytics.scans")}
          >
            {scans.series.map((item) => (
              <div key={item.day}>
                {item.day} {item.total}
              </div>
            ))}
          </div>
          <table>
            <caption>{t("analytics.hours")}</caption>
            <tbody>
              <tr>
                {scans.hours.map((value, hour) => (
                  <td key={hour}>
                    {hour} {value}
                  </td>
                ))}
              </tr>
            </tbody>
          </table>
          <List title={t("analytics.devices")} rows={scans.devices} />
          <List title={t("analytics.geo")} rows={scans.geo} />
          <List title={t("analytics.sources")} rows={scans.sources} />
          <List
            title={t("analytics.top")}
            rows={scans.top.map((item) => ({
              name: item.ident,
              total: item.total,
            }))}
          />
        </>
      )}
      <p>
        <a href="/api/v1/analytics/export?format=csv">{t("analytics.csv")}</a>
      </p>
      <p>
        <a href="/api/v1/analytics/export?format=pdf">{t("analytics.pdf")}</a>
      </p>
      <SelectField
        id="digest"
        label={t("analytics.digest")}
        value={digest}
        onChange={setDigest}
        options={[
          { value: "off", label: t("analytics.digestOff") },
          { value: "daily", label: t("analytics.digestDaily") },
          { value: "weekly", label: t("analytics.digestWeekly") },
        ]}
      />
      <TextField
        id="alert-min"
        label={t("analytics.alert")}
        value={alertMin}
        onChange={setAlertMin}
        inputMode="numeric"
      />
      <Button onClick={() => void saveNotify()}>
        {t("analytics.saveNotify")}
      </Button>
      {notice ? <p role="status">{notice}</p> : null}
    </div>
  );
}

function List({ title, rows }: { title: string; rows: Bucket[] }) {
  if (rows.length === 0) return null;
  return (
    <ul>
      {rows.map((row) => (
        <li key={`${title}-${row.name}`}>
          {title} {row.name} {row.total}
        </li>
      ))}
    </ul>
  );
}
