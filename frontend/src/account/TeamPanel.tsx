import { useEffect, useState } from "react";

import { Button, SelectField, TextField } from "../design/ui";
import { useI18n } from "../i18n/I18nProvider";
import { api } from "./api";

type Org = { id: number; name: string; role: string };
type AuditRow = { action: string; at: string };

export function TeamPanel() {
  const { t } = useI18n();
  const [orgs, setOrgs] = useState<Org[]>([]);
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [role, setRole] = useState("member");
  const [project, setProject] = useState("");
  const [audit, setAudit] = useState<AuditRow[]>([]);
  const [secret, setSecret] = useState("");
  const [code, setCode] = useState("");
  const [sso, setSso] = useState("none");
  const [color, setColor] = useState("");
  const [host, setHost] = useState("");
  const [domain, setDomain] = useState("");
  const [notice, setNotice] = useState("");

  const current = orgs[0];

  async function load() {
    const response = await api("/api/v1/orgs");
    if (!response.ok) return;
    const rows = (await response.json()) as Org[];
    setOrgs(rows);
    const first = rows[0];
    if (!first) return;
    const journal = await api(`/api/v1/orgs/${first.id}/audit`);
    if (journal.ok) setAudit((await journal.json()) as AuditRow[]);
  }

  useEffect(() => {
    let live = true;
    void api("/api/v1/orgs")
      .then(async (response) => {
        if (!live || !response.ok) return;
        const rows = (await response.json()) as Org[];
        if (!live) return;
        setOrgs(rows);
        const first = rows[0];
        if (!first) return;
        const journal = await api(`/api/v1/orgs/${first.id}/audit`);
        if (live && journal.ok) setAudit((await journal.json()) as AuditRow[]);
      })
      .catch(() => {
        if (live) setOrgs([]);
      });
    return () => {
      live = false;
    };
  }, []);

  async function createOrg() {
    const response = await api("/api/v1/orgs", {
      method: "POST",
      body: JSON.stringify({ name }),
    });
    if (!response.ok) return;
    setName("");
    await load();
  }

  async function sendInvite() {
    if (!current) return;
    const response = await api(`/api/v1/orgs/${current.id}/invites`, {
      method: "POST",
      body: JSON.stringify({ email, role }),
    });
    setNotice(response.ok ? t("account.inviteSend") : "");
    if (response.ok) await load();
  }

  async function createProject() {
    if (!current) return;
    const response = await api(`/api/v1/orgs/${current.id}/projects`, {
      method: "POST",
      body: JSON.stringify({ name: project }),
    });
    if (response.ok) {
      setProject("");
      await load();
    }
  }

  async function startTotp() {
    const response = await api("/api/v1/auth/totp/start", {
      method: "POST",
      body: "{}",
    });
    if (response.ok) {
      const body = (await response.json()) as { secret: string };
      setSecret(body.secret);
    }
  }

  async function confirmTotp() {
    const response = await api("/api/v1/auth/totp/confirm", {
      method: "POST",
      body: JSON.stringify({ code }),
    });
    setNotice(response.ok ? t("account.totpConfirm") : "");
  }

  async function saveSso() {
    if (!current) return;
    await api(`/api/v1/orgs/${current.id}/sso`, {
      method: "POST",
      body: JSON.stringify({ kind: sso }),
    });
  }

  async function saveBrand() {
    if (!current) return;
    const response = await api(`/api/v1/orgs/${current.id}/branding`, {
      method: "POST",
      body: JSON.stringify({ color, panelHost: host }),
    });
    setNotice(response.ok ? t("account.saveBrand") : "");
  }

  async function addDomain() {
    if (!current) return;
    const response = await api(`/api/v1/orgs/${current.id}/domains`, {
      method: "POST",
      body: JSON.stringify({ hostname: domain, whiteLabel: false }),
    });
    if (response.ok) setDomain("");
  }

  return (
    <section className="stack" aria-labelledby="team-title">
      <h2 id="team-title">{t("account.team")}</h2>
      <TextField
        id="org-name"
        label={t("account.orgName")}
        value={name}
        onChange={setName}
      />
      <Button onClick={() => void createOrg()}>{t("account.createOrg")}</Button>
      {current ? (
        <>
          <p>
            {current.name}{" "}
            {current.role === "owner"
              ? t("account.roleOwner")
              : current.role === "admin"
                ? t("account.roleAdmin")
                : current.role === "observer"
                  ? t("account.roleObserver")
                  : t("account.roleMember")}
          </p>
          <TextField
            id="invite-email"
            label={t("account.inviteEmail")}
            value={email}
            onChange={setEmail}
          />
          <SelectField
            id="invite-role"
            label={t("account.role")}
            value={role}
            onChange={setRole}
            options={[
              { value: "admin", label: t("account.roleAdmin") },
              { value: "member", label: t("account.roleMember") },
              { value: "observer", label: t("account.roleObserver") },
            ]}
          />
          <Button onClick={() => void sendInvite()}>
            {t("account.inviteSend")}
          </Button>
          <TextField
            id="project-name"
            label={t("account.projectName")}
            value={project}
            onChange={setProject}
          />
          <Button onClick={() => void createProject()}>
            {t("account.createProject")}
          </Button>
          <ul>
            {audit.map((row) => (
              <li key={`${row.at}-${row.action}`}>
                {t("account.audit")} {row.action}
              </li>
            ))}
          </ul>
          <SelectField
            id="sso-kind"
            label={t("account.ssoKind")}
            value={sso}
            onChange={setSso}
            options={[
              { value: "none", label: "none" },
              { value: "test", label: "test" },
              { value: "oidc", label: "oidc" },
              { value: "saml", label: "saml" },
            ]}
          />
          <Button onClick={() => void saveSso()}>{t("account.saveSso")}</Button>
          <TextField
            id="brand-color"
            label={t("account.brandColor")}
            value={color}
            onChange={setColor}
          />
          <TextField
            id="panel-host"
            label={t("account.panelHost")}
            value={host}
            onChange={setHost}
          />
          <Button onClick={() => void saveBrand()}>
            {t("account.saveBrand")}
          </Button>
          <TextField
            id="org-domain"
            label={t("account.domainHost")}
            value={domain}
            onChange={setDomain}
          />
          <Button onClick={() => void addDomain()}>
            {t("account.addDomain")}
          </Button>
        </>
      ) : null}
      <Button onClick={() => void startTotp()}>{t("account.totpStart")}</Button>
      {secret ? (
        <p>
          {t("account.totpSecret")} {secret}
        </p>
      ) : null}
      <TextField
        id="totp-code"
        label={t("account.totpCode")}
        value={code}
        onChange={setCode}
        inputMode="numeric"
      />
      <Button onClick={() => void confirmTotp()}>
        {t("account.totpConfirm")}
      </Button>
      {notice ? <p role="status">{notice}</p> : null}
    </section>
  );
}
