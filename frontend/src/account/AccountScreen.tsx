import { useEffect, useState } from "react";

import {
  Button,
  SelectField,
  StatusBlock,
  SwitchField,
  TextField,
  Warning,
} from "../design/ui";
import { useI18n } from "../i18n/I18nProvider";
import { api, loadSession, type Session } from "./api";
import { DeveloperPanel } from "./DeveloperPanel";
import { TeamPanel } from "./TeamPanel";

type Folder = { id: number; name: string };
type CodeRow = {
  id: string;
  title: string;
  kind: string;
  status: string;
  role: string;
  mode?: string;
};

const CLOSED: Session = { authenticated: false, publicSignup: false };

export function AccountScreen() {
  const { t } = useI18n();
  const [session, setSession] = useState<Session>(CLOSED);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [resetToken, setResetToken] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [query, setQuery] = useState("");
  const [codes, setCodes] = useState<CodeRow[]>([]);
  const [folders, setFolders] = useState<Folder[]>([]);
  const [folder, setFolder] = useState("");
  const [folderName, setFolderName] = useState("");
  const [tagName, setTagName] = useState("");
  const [templateName, setTemplateName] = useState("");
  const [picked, setPicked] = useState<string[]>([]);
  const [color, setColor] = useState("#111827");
  const [acknowledge, setAcknowledge] = useState(false);
  const [destination, setDestination] = useState("");
  const [scanner, setScanner] = useState("");
  const [shortSlug, setShortSlug] = useState("");
  const [shortUrl, setShortUrl] = useState("");
  const [metrika, setMetrika] = useState(false);
  const [mfaTicket, setMfaTicket] = useState("");
  const [mfaCode, setMfaCode] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [analyticsConsent, setAnalyticsConsent] = useState(false);
  const [mailConsent, setMailConsent] = useState(false);
  const [appeal, setAppeal] = useState("");

  async function reload(nextQuery = query, nextFolder = folder) {
    const params = new URLSearchParams();
    if (nextQuery) params.set("q", nextQuery);
    if (nextFolder) params.set("folder", nextFolder);
    const [rows, dirs] = await Promise.all([
      api(`/api/v1/codes?${params.toString()}`),
      api("/api/v1/folders"),
    ]);
    if (rows.ok) setCodes((await rows.json()) as CodeRow[]);
    if (dirs.ok) setFolders((await dirs.json()) as Folder[]);
  }

  useEffect(() => {
    let live = true;
    void loadSession()
      .then(async (next) => {
        if (!live) return;
        setSession(next);
        if (next.authenticated) {
          await reload();
          const me = await api("/api/v1/me");
          if (!live || !me.ok) return;
          const body = (await me.json()) as {
            displayName?: string;
            consents?: { analytics?: boolean; mailing?: boolean };
          };
          setDisplayName(body.displayName ?? "");
          setAnalyticsConsent(Boolean(body.consents?.analytics));
          setMailConsent(Boolean(body.consents?.mailing));
        }
      })
      .catch(() => {
        if (live) setSession(CLOSED);
      });
    return () => {
      live = false;
    };
    // The first paint is the closed sign-in form. The session check follows it.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function signIn() {
    setError("");
    await loadSession();
    const response = await api("/api/v1/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
    if (!response.ok) {
      setError(t("warn.generic"));
      return;
    }
    const body = (await response.json()) as { mfa?: boolean; ticket?: string };
    if (body.mfa && body.ticket) {
      setMfaTicket(body.ticket);
      setPassword("");
      return;
    }
    const next = await loadSession();
    setSession(next);
    setPassword("");
    await reload();
  }

  async function confirmMfa() {
    setError("");
    const response = await api("/api/v1/auth/login/totp", {
      method: "POST",
      body: JSON.stringify({ ticket: mfaTicket, code: mfaCode }),
    });
    if (!response.ok) {
      setError(t("warn.generic"));
      return;
    }
    setMfaTicket("");
    setMfaCode("");
    const next = await loadSession();
    setSession(next);
    await reload();
  }

  async function requestReset() {
    setError("");
    await loadSession();
    await api("/api/v1/auth/password-reset", {
      method: "POST",
      body: JSON.stringify({ email }),
    });
    setNotice(t("account.reset"));
  }

  async function applyReset() {
    setError("");
    await loadSession();
    const response = await api("/api/v1/auth/password-reset/confirm", {
      method: "POST",
      body: JSON.stringify({ token: resetToken, password }),
    });
    setNotice(response.ok ? t("account.applyReset") : "");
    setError(response.ok ? "" : t("warn.generic"));
  }

  async function leave(revoke: boolean) {
    const response = await api(
      revoke ? "/api/v1/auth/revoke" : "/api/v1/auth/logout",
      { method: "POST", body: "{}" },
    );
    if (!response.ok) {
      setError(t("warn.generic"));
      return;
    }
    setError("");
    setNotice("");
    setSession(CLOSED);
    setCodes([]);
  }

  async function send(path: string, body: unknown, method = "POST") {
    const response = await api(path, {
      method,
      body: JSON.stringify(body),
    });
    if (!response.ok) {
      setError(t("warn.generic"));
      return;
    }
    setError("");
    await reload();
  }

  async function uploadFile(file: File) {
    const body = new FormData();
    body.append("file", file);
    const response = await api("/api/v1/assets", { method: "POST", body });
    setNotice(response.ok ? t("account.uploaded") : "");
    setError(response.ok ? "" : t("warn.generic"));
  }

  if (!session.authenticated) {
    return (
      <section className="stack" aria-labelledby="account-title">
        <h1 id="account-title">{t("account.login")}</h1>
        <p>{t("account.signupClosed")}</p>
        <p>
          <a href="/legal/privacy/">{t("account.legalPrivacy")}</a>
          {" · "}
          <a href="/legal/offer/">{t("account.legalOffer")}</a>
          {" · "}
          <a href="/legal/rights/">{t("account.legalRights")}</a>
        </p>
        <form
          className="stack"
          onSubmit={(event) => {
            event.preventDefault();
            void signIn();
          }}
        >
          <TextField
            id="account-email"
            label={t("account.email")}
            value={email}
            onChange={setEmail}
          />
          <TextField
            id="account-password"
            label={t("account.password")}
            type="password"
            value={password}
            onChange={setPassword}
          />
          <Button variant="primary" type="submit">
            {t("account.submit")}
          </Button>
          {mfaTicket ? (
            <>
              <TextField
                id="mfa-code"
                label={t("account.mfaPrompt")}
                value={mfaCode}
                onChange={setMfaCode}
                inputMode="numeric"
              />
              <Button type="button" onClick={() => void confirmMfa()}>
                {t("account.mfaSubmit")}
              </Button>
            </>
          ) : null}
        </form>
        <TextField
          id="reset-token"
          label={t("account.resetToken")}
          value={resetToken}
          onChange={setResetToken}
        />
        <div className="row">
          <Button onClick={() => void requestReset()}>
            {t("account.reset")}
          </Button>
          <Button onClick={() => void applyReset()}>
            {t("account.applyReset")}
          </Button>
        </div>
        {error ? (
          <div role="alert">
            <Warning title={t("warn.scanTitle")}>{error}</Warning>
          </div>
        ) : null}
        {notice ? <p role="status">{notice}</p> : null}
      </section>
    );
  }

  return (
    <section className="stack" aria-labelledby="account-title">
      <h1 id="account-title">{t("account.title")}</h1>
      <p>{session.email}</p>
      <div className="row">
        <Button onClick={() => void leave(false)}>{t("account.logout")}</Button>
        <Button onClick={() => void leave(true)}>{t("account.revoke")}</Button>
      </div>
      <div className="row">
        <TextField
          id="code-search"
          label={t("account.search")}
          value={query}
          onChange={setQuery}
        />
        <Button onClick={() => void reload()}>{t("account.find")}</Button>
      </div>
      <SelectField
        id="code-folder"
        label={t("account.folder")}
        value={folder}
        onChange={setFolder}
        options={[
          { value: "", label: t("account.folderAll") },
          ...folders.map((item) => ({
            value: String(item.id),
            label: item.name,
          })),
        ]}
      />
      <div className="row">
        <TextField
          id="folder-name"
          label={t("account.folderName")}
          value={folderName}
          onChange={setFolderName}
        />
        <Button
          onClick={() =>
            void send("/api/v1/folders", { name: folderName }).then(() =>
              setFolderName(""),
            )
          }
        >
          {t("account.createFolder")}
        </Button>
      </div>
      {codes.length === 0 ? (
        <StatusBlock kind="empty" title={t("account.empty")} />
      ) : (
        <div className="table-scroll">
          <table>
            <caption>{t("account.title")}</caption>
            <thead>
              <tr>
                <th>{t("account.open")}</th>
                <th>{t("account.kind")}</th>
                <th>{t("mode.label")}</th>
                <th>{t("account.status")}</th>
              </tr>
            </thead>
            <tbody>
              {codes.map((code) => (
                <tr key={code.id}>
                  <td>
                    <label>
                      <input
                        type="checkbox"
                        checked={picked.includes(code.id)}
                        onChange={() =>
                          setPicked((current) =>
                            current.includes(code.id)
                              ? current.filter((id) => id !== code.id)
                              : [...current, code.id],
                          )
                        }
                      />{" "}
                      {code.title}
                    </label>
                  </td>
                  <td>{code.kind}</td>
                  <td>
                    {code.mode === "dynamic"
                      ? t("mode.dynamic")
                      : t("mode.static")}
                  </td>
                  <td>
                    {code.status === "archived"
                      ? t("account.archived")
                      : t("account.active")}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <div className="row">
        <Button
          onClick={() => {
            const id = picked[0];
            if (id) void send(`/api/v1/codes/${id}/clone`, {});
          }}
        >
          {t("account.clone")}
        </Button>
        <Button
          onClick={() =>
            void send("/api/v1/cabinet/bulk", {
              ids: picked,
              action: "archive",
            })
          }
        >
          {t("account.archive")}
        </Button>
        <Button
          onClick={() =>
            void send("/api/v1/cabinet/bulk", { ids: picked, action: "delete" })
          }
        >
          {t("account.remove")}
        </Button>
      </div>
      <div className="row">
        <TextField
          id="tag-name"
          label={t("account.tag")}
          value={tagName}
          onChange={setTagName}
        />
        <Button
          onClick={() =>
            void send("/api/v1/cabinet/bulk", {
              ids: picked,
              action: "tag",
              tag: tagName,
            })
          }
        >
          {t("account.addTag")}
        </Button>
      </div>
      <TextField
        id="design-color"
        label={t("account.color")}
        value={color}
        onChange={setColor}
      />
      <TextField
        id="destination-url"
        label={t("account.destination")}
        value={destination}
        onChange={setDestination}
      />
      <div className="row">
        <Button onClick={() => void changeDestination()}>
          {t("account.changeDestination")}
        </Button>
        <Button onClick={() => void setLinkStatus("disabled")}>
          {t("account.disable")}
        </Button>
        <Button onClick={() => void setLinkStatus("active")}>
          {t("account.enable")}
        </Button>
      </div>
      {scanner ? (
        <p>
          {t("account.scannerSees")} {scanner}
        </p>
      ) : null}
      <div className="row">
        <TextField
          id="short-slug"
          label={t("account.shortSlug")}
          value={shortSlug}
          onChange={setShortSlug}
        />
        <TextField
          id="short-url"
          label={t("account.shortUrl")}
          value={shortUrl}
          onChange={setShortUrl}
        />
        <Button onClick={() => void createShort()}>
          {t("account.createShort")}
        </Button>
        <SwitchField
          label={t("account.metrika")}
          checked={metrika}
          onChange={setMetrika}
        />
      </div>
      <div className="row">
        <Button
          onClick={() => {
            const id = picked[0];
            if (id)
              void send(
                `/api/v1/codes/${id}`,
                { style: { foreground: color } },
                "PATCH",
              );
          }}
        >
          {t("account.saveDesign")}
        </Button>
        <TextField
          id="template-name"
          label={t("account.template")}
          value={templateName}
          onChange={setTemplateName}
        />
        <Button
          onClick={() =>
            void send("/api/v1/templates", {
              name: templateName,
              style: { foreground: color },
            })
          }
        >
          {t("account.saveTemplate")}
        </Button>
      </div>
      <label className="field" htmlFor="asset-file">
        <span>{t("account.upload")}</span>
        <input
          id="asset-file"
          type="file"
          onChange={(event) => {
            const file = event.target.files?.[0];
            if (file) void uploadFile(file);
          }}
        />
      </label>
      <h2>{t("account.meTitle")}</h2>
      <p>{t("account.meLead")}</p>
      <p>{t("account.consentOff")}</p>
      <TextField
        id="display-name"
        label={t("account.meName")}
        value={displayName}
        onChange={setDisplayName}
      />
      <Button onClick={() => void saveName()}>{t("account.meSaveName")}</Button>
      <SwitchField
        label={t("account.consentAnalytics")}
        checked={analyticsConsent}
        onChange={(value) => void saveConsent("analytics", value)}
      />
      <SwitchField
        label={t("account.consentMailing")}
        checked={mailConsent}
        onChange={(value) => void saveConsent("mailing", value)}
      />
      <TextField
        id="appeal-note"
        label={t("account.meAppeal")}
        value={appeal}
        onChange={setAppeal}
      />
      <Button onClick={() => void sendAppeal()}>
        {t("account.meAppealSend")}
      </Button>
      <p>
        <a href="/api/v1/me/export">{t("account.meExport")}</a>
      </p>
      <p>
        <a href="/legal/privacy/">{t("account.legalPrivacy")}</a>
        {" · "}
        <a href="/legal/rights/">{t("account.legalRights")}</a>
      </p>
      <Warning title={t("account.deleteTitle")}>
        {t("account.deleteBody")}
      </Warning>
      <SwitchField
        label={t("account.acknowledge")}
        checked={acknowledge}
        onChange={setAcknowledge}
      />
      <Button onClick={() => void removeAccount()}>
        {t("account.deleteConfirm")}
      </Button>
      <TeamPanel />
      <DeveloperPanel />
      {error ? (
        <div role="alert">
          <Warning title={t("warn.scanTitle")}>{error}</Warning>
        </div>
      ) : null}
      {notice ? <p role="status">{notice}</p> : null}
    </section>
  );

  async function changeDestination() {
    const id = picked[0];
    if (!id) return;
    const response = await api(`/api/v1/codes/${id}/destination`, {
      method: "POST",
      body: JSON.stringify({ url: destination }),
    });
    if (!response.ok) {
      setError(t("warn.generic"));
      return;
    }
    const preview = await api(`/api/v1/codes/${id}/scan-preview`);
    const body = preview.ok ? ((await preview.json()) as { url?: string }) : {};
    setScanner(body.url ?? "");
    setError("");
    setNotice(t("account.destinationSaved"));
  }

  async function setLinkStatus(status: string) {
    const id = picked[0];
    if (!id) return;
    await send(`/api/v1/codes/${id}/destination`, { status });
  }

  async function createShort() {
    const response = await api("/api/v1/links", {
      method: "POST",
      body: JSON.stringify({
        slug: shortSlug,
        url: shortUrl,
        utm: metrika
          ? { utm_medium: "qr", utm_campaign: shortSlug, utm_content: "qr" }
          : undefined,
      }),
    });
    if (!response.ok) {
      setError(t("warn.generic"));
      return;
    }
    setError("");
    setNotice(t("account.shortSaved"));
    setShortSlug("");
  }

  async function saveName() {
    const response = await api("/api/v1/me", {
      method: "PATCH",
      body: JSON.stringify({ displayName }),
    });
    setNotice(response.ok ? t("account.meSaveName") : "");
    setError(response.ok ? "" : t("warn.generic"));
  }

  async function saveConsent(kind: "analytics" | "mailing", granted: boolean) {
    if (kind === "analytics") setAnalyticsConsent(granted);
    else setMailConsent(granted);
    const response = await api("/api/v1/me/consents", {
      method: "POST",
      body: JSON.stringify({ kind, granted }),
    });
    setError(response.ok ? "" : t("warn.generic"));
    setNotice(response.ok ? t("account.consentOff") : "");
  }

  async function sendAppeal() {
    const response = await api("/api/v1/me/appeals", {
      method: "POST",
      body: JSON.stringify({ note: appeal, kind: "appeal" }),
    });
    setNotice(response.ok ? t("account.meAppealSent") : "");
    setError(response.ok ? "" : t("warn.generic"));
    if (response.ok) setAppeal("");
  }

  async function removeAccount() {
    const response = await api("/api/v1/account/deletion", {
      method: "POST",
      body: JSON.stringify({ password, acknowledge }),
    });
    if (!response.ok) {
      setError(t("warn.generic"));
      return;
    }
    setSession(CLOSED);
    setCodes([]);
  }
}
