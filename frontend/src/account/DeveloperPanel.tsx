import { useEffect, useState } from "react";

import { Button, SelectField, TextField, Warning } from "../design/ui";
import { useI18n } from "../i18n/I18nProvider";
import { api } from "./api";

type KeyRow = { id: string; name: string; prefix: string; revoked: boolean };
type CatalogItem = { kind: string; mode: string };

const CATALOG: CatalogItem[] = [
  { kind: "zapier", mode: "adapter" },
  { kind: "hubspot", mode: "adapter" },
  { kind: "make", mode: "adapter" },
  { kind: "workato", mode: "adapter" },
  { kind: "sheets", mode: "adapter" },
  { kind: "slack", mode: "adapter" },
  { kind: "canva", mode: "adapter" },
  { kind: "meta", mode: "stub" },
  { kind: "ads", mode: "stub" },
];

export function DeveloperPanel() {
  const { t } = useI18n();
  const [name, setName] = useState("");
  const [scopes, setScopes] = useState("codes:read");
  const [token, setToken] = useState("");
  const [keys, setKeys] = useState<KeyRow[]>([]);
  const [hook, setHook] = useState("");
  const [csv, setCsv] = useState("title,kind,payload\n");
  const [kinds, setKinds] = useState<CatalogItem[]>(CATALOG);
  const [kind, setKind] = useState("slack");
  const [integrationToken, setIntegrationToken] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    let live = true;
    void api("/api/v1/developer/keys")
      .then(async (response) => {
        if (!live || !response.ok) return;
        setKeys((await response.json()) as KeyRow[]);
      })
      .catch(() => {
        if (live) setKeys([]);
      });
    void api("/api/v1/developer/integrations")
      .then(async (response) => {
        if (!live || !response.ok) return;
        const body = (await response.json()) as { catalog: CatalogItem[] };
        if (!live) return;
        setKinds(body.catalog);
        if (body.catalog[0]) setKind(body.catalog[0].kind);
      })
      .catch(() => {
        if (live) setKinds([]);
      });
    return () => {
      live = false;
    };
  }, []);

  async function refresh() {
    const response = await api("/api/v1/developer/keys");
    if (response.ok) setKeys((await response.json()) as KeyRow[]);
  }

  async function createKey() {
    setToken("");
    const response = await api("/api/v1/developer/keys", {
      method: "POST",
      body: JSON.stringify({
        name,
        scopes: scopes
          .split(",")
          .map((item) => item.trim())
          .filter(Boolean),
      }),
    });
    if (!response.ok) return;
    const body = (await response.json()) as { token: string };
    setToken(body.token);
    setName("");
    await refresh();
  }

  async function revoke(id: string) {
    const response = await api(`/api/v1/developer/keys/${id}/revoke`, {
      method: "POST",
      body: JSON.stringify({}),
    });
    if (!response.ok) return;
    setToken("");
    await refresh();
  }

  async function saveHook() {
    const response = await api("/api/v1/developer/webhooks", {
      method: "POST",
      body: JSON.stringify({ url: hook, events: ["scan.created"] }),
    });
    setNotice(response.ok ? t("account.apiWebhookSave") : "");
  }

  async function runBulk() {
    const response = await api("/api/v1/developer/bulk", {
      method: "POST",
      body: JSON.stringify({ csv, style: { foreground: "#111827" } }),
    });
    if (!response.ok) {
      setNotice("");
      return;
    }
    const body = (await response.json()) as { status: string; done: number };
    setNotice(`${body.status} ${body.done}`);
  }

  async function checkIntegration() {
    const created = await api("/api/v1/developer/integrations", {
      method: "POST",
      body: JSON.stringify({
        kind,
        name: kind,
        token: integrationToken,
      }),
    });
    if (!created.ok) return;
    const row = (await created.json()) as { id: number };
    const checked = await api(
      `/api/v1/developer/integrations/${row.id}/check`,
      { method: "POST", body: JSON.stringify({}) },
    );
    setNotice(checked.ok ? t("account.apiChecked") : "");
    setIntegrationToken("");
  }

  return (
    <section className="stack">
      <h2>{t("account.apiTitle")}</h2>
      <TextField
        id="api-key-name"
        label={t("account.apiKeyName")}
        value={name}
        onChange={setName}
      />
      <TextField
        id="api-scopes"
        label={t("account.apiScopes")}
        value={scopes}
        onChange={setScopes}
      />
      <Button onClick={() => void createKey()}>{t("account.apiCreate")}</Button>
      {token ? (
        <Warning title={t("account.apiTokenOnce")}>{token}</Warning>
      ) : null}
      <ul>
        {keys.map((row) => (
          <li key={row.id}>
            {row.name} {row.prefix}{" "}
            {row.revoked ? (
              <span>{t("account.apiRevoked")}</span>
            ) : (
              <Button onClick={() => void revoke(row.id)}>
                {t("account.apiRevoke")}
              </Button>
            )}
          </li>
        ))}
      </ul>
      <TextField
        id="api-hook"
        label={t("account.apiWebhook")}
        value={hook}
        onChange={setHook}
      />
      <Button onClick={() => void saveHook()}>
        {t("account.apiWebhookSave")}
      </Button>
      <label className="field" htmlFor="api-csv">
        <span>{t("account.apiBulk")}</span>
        <textarea
          id="api-csv"
          rows={4}
          value={csv}
          onChange={(event) => setCsv(event.target.value)}
        />
      </label>
      <Button onClick={() => void runBulk()}>{t("account.apiBulkRun")}</Button>
      <SelectField
        id="api-kind"
        label={t("account.apiIntegration")}
        value={kind}
        onChange={setKind}
        options={kinds.map((item) => ({
          value: item.kind,
          label: `${item.kind} (${item.mode})`,
        }))}
      />
      <TextField
        id="api-integration-token"
        label={t("account.apiToken")}
        value={integrationToken}
        onChange={setIntegrationToken}
        type="password"
      />
      <Button onClick={() => void checkIntegration()}>
        {t("account.apiCheck")}
      </Button>
      <p>
        <a href="/limits/">{t("account.apiLimits")}</a>
      </p>
      <p>
        <a href="/api/v1/guide/">{t("account.apiGuide")}</a>
      </p>
      {notice ? <p role="status">{notice}</p> : null}
    </section>
  );
}
