import { useState } from "react";

import { api, loadSession } from "../account/api";
import { useI18n } from "../i18n/I18nProvider";
import { encodeMatrix } from "../qr/matrix";
import type { LabReport } from "../qr/lab";
import { defaultStyle, svgMarkup } from "../qr/render";
import { CameraCheck, HelpLinks, ReferenceTable, ScoreBlock } from "./lab-ui";
import {
  accountComplete,
  bikComplete,
  maskAccount,
  maskBik,
  maskPhone,
  phoneComplete,
} from "./masks";
import { useTheme } from "./theme";
import {
  Button,
  Card,
  DataTable,
  HelpTip,
  Modal,
  NoticeBanner,
  PrivacyMark,
  SelectField,
  StatusBlock,
  SwitchField,
  TextField,
  ToastRegion,
  Warning,
} from "./ui";
import "./screens.css";

export { EditorScreen } from "./Editor";

export function LandingScreen() {
  const { t } = useI18n();
  return (
    <div className="stack">
      <h1>{t("landing.title")}</h1>
      <p>{t("landing.lead")}</p>
      <p>{t("landing.simple")}</p>
      <PrivacyMark label={t("privacy.mark")} />
      <div className="callouts">
        <Card title={t("landing.quiet")}>{t("landing.quietBody")}</Card>
        <Card title={t("landing.data")}>{t("landing.dataBody")}</Card>
        <Card title={t("landing.check")}>{t("landing.checkBody")}</Card>
        <Card title={t("landing.print")}>{t("landing.printBody")}</Card>
      </div>
    </div>
  );
}

export function LabScreen() {
  const { t } = useI18n();
  const saved = window.sessionStorage.getItem("qr_lab_report");
  let report: LabReport | null = null;
  if (saved) {
    try {
      const parsed = JSON.parse(saved) as LabReport;
      if (typeof parsed.score === "number") {
        report = parsed;
      }
    } catch {
      report = null;
    }
  }
  const sample = svgMarkup(
    encodeMatrix("https://example.com"),
    defaultStyle(),
    256,
  );
  return (
    <div className="stack">
      <h1>{t("lab.title")}</h1>
      <p>{t("lab.note")}</p>
      <p>{t("lab.notGuarantee")}</p>
      <ScoreBlock report={report} />
      <ReferenceTable />
      <figure className="stage" aria-label={t("lab.caseGood")}>
        <div dangerouslySetInnerHTML={{ __html: sample }} />
      </figure>
      <CameraCheck expected="https://example.com" />
      <HelpLinks />
    </div>
  );
}

export { AccountScreen } from "../account/AccountScreen";

export function BuilderScreen() {
  const { t } = useI18n();
  const [template, setTemplate] = useState("menu");
  const [title, setTitle] = useState("");
  const [slug, setSlug] = useState("");
  const [link, setLink] = useState("");
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  async function publish() {
    setError("");
    setNotice("");
    const session = await loadSession();
    if (!session.authenticated) {
      setNotice(t("builder.needLogin"));
      return;
    }
    const href = link.trim();
    const blocks =
      template === "card"
        ? [
            { type: "heading", text: title },
            { type: "text", text: title },
          ]
        : [
            { type: "heading", text: title },
            {
              type:
                template === "menu"
                  ? "menu_item"
                  : template === "multilink"
                    ? "link"
                    : template,
              text: title,
              href,
            },
          ];
    const created = await api("/api/v1/landings", {
      method: "POST",
      body: JSON.stringify({
        title,
        kind: template === "card" ? "site" : template,
        slug,
        blocks,
      }),
    });
    if (!created.ok) {
      setError(t("warn.generic"));
      return;
    }
    const page = (await created.json()) as { id: number };
    const published = await api(`/api/v1/landings/${page.id}/publish`, {
      method: "POST",
      body: JSON.stringify({ mode: "path" }),
    });
    if (!published.ok) {
      setError(t("warn.generic"));
      return;
    }
    setNotice(`${t("builder.published")} /p/${slug}`);
  }

  return (
    <div className="stack">
      <h1>{t("builder.title")}</h1>
      <p>{t("builder.lead")}</p>
      <p>{t("builder.formsClosed")}</p>
      <SelectField
        id="landing-template"
        label={t("builder.template")}
        value={template}
        onChange={setTemplate}
        options={[
          { value: "menu", label: t("builder.menu") },
          { value: "multilink", label: t("builder.links") },
          { value: "card", label: t("builder.card") },
          { value: "reviews", label: t("builder.reviews") },
        ]}
      />
      <TextField
        id="landing-title"
        label={t("builder.pageTitle")}
        value={title}
        onChange={setTitle}
      />
      <TextField
        id="landing-slug"
        label={t("builder.slug")}
        value={slug}
        onChange={setSlug}
      />
      <TextField
        id="landing-link"
        label={t("builder.link")}
        value={link}
        onChange={setLink}
      />
      <Button onClick={() => void publish()}>{t("builder.publish")}</Button>
      {notice ? <p role="status">{notice}</p> : null}
      {error ? (
        <div role="alert">
          <Warning title={t("warn.scanTitle")}>{error}</Warning>
        </div>
      ) : null}
    </div>
  );
}

export { AnalyticsScreen } from "../analytics/AnalyticsScreen";

export function HelpScreen() {
  const { t } = useI18n();
  return (
    <div className="stack">
      <h1>{t("nav.help")}</h1>
      <HelpTip
        label={t("help.open")}
        title={t("help.scanTitle")}
        href="/help/#scan"
      >
        {t("help.scanBody")}
      </HelpTip>
      <HelpTip
        label={t("help.open")}
        title={t("help.dynamicTitle")}
        href="/help/#dynamic"
      >
        {t("help.dynamicBody")}
      </HelpTip>
      <HelpTip
        label={t("help.open")}
        title={t("help.honestTitle")}
        href="/help/#honest"
      >
        {t("help.honestBody")}
      </HelpTip>
      <HelpTip
        label={t("help.open")}
        title={t("help.printTitle")}
        href="/help/#print"
      >
        {t("help.printBody")}
      </HelpTip>
      <HelpTip
        label={t("help.open")}
        title={t("help.sizeTitle")}
        href="/help/#size"
      >
        {t("help.sizeBody")}
      </HelpTip>
      <HelpTip
        label={t("help.open")}
        title={t("help.gostTitle")}
        href="/help/#gost"
      >
        {t("help.gostBody")}
      </HelpTip>
      <HelpTip
        label={t("help.open")}
        title={t("help.sbpTitle")}
        href="/help/#sbp"
      >
        {t("help.sbpBody")}
      </HelpTip>
      <HelpTip
        label={t("help.open")}
        title={t("help.wifiCardTitle")}
        href="/help/#wifi-card"
      >
        {t("help.wifiCardBody")}
      </HelpTip>
      <HelpTip
        label={t("help.open")}
        title={t("help.rightsTitle")}
        href="/help/#rights"
      >
        {t("help.rightsBody")}
      </HelpTip>
      <p>{t("help.disclaimer")}</p>
    </div>
  );
}

export function GalleryScreen() {
  const { t } = useI18n();
  const {
    theme,
    setTheme,
    motion,
    setMotion,
    quality,
    setQuality,
    reducedBySystem,
  } = useTheme();
  const [phone, setPhone] = useState("");
  const [bik, setBik] = useState("");
  const [account, setAccount] = useState("");
  const [ecc, setEcc] = useState("m");
  const [simple, setSimple] = useState(true);
  const [open, setOpen] = useState(false);
  const [toast, setToast] = useState<string | null>(null);
  const [status, setStatus] = useState<"ready" | "loading" | "error" | "empty">(
    "ready",
  );
  return (
    <div className="stack">
      <h1>{t("gallery.title")}</h1>
      <p>{t("gallery.lead")}</p>
      <p className="hint">{t("theme.note")}</p>
      <div className="cluster" role="group" aria-label={t("theme.label")}>
        <Button onClick={() => setTheme("blueprint")}>
          {t("theme.blueprint")}
        </Button>
        <Button onClick={() => setTheme("paper")}>{t("theme.paper")}</Button>
        <Button onClick={() => setTheme("scan")}>{t("theme.scan")}</Button>
      </div>
      <p className="mono">
        {t(`theme.${theme}`)} / {t(`motion.${quality}`)}
      </p>
      <div className="cluster" role="group" aria-label={t("motion.label")}>
        <Button onClick={() => setQuality("low")}>{t("motion.low")}</Button>
        <Button onClick={() => setQuality("medium")}>
          {t("motion.medium")}
        </Button>
        <Button onClick={() => setQuality("high")}>{t("motion.high")}</Button>
        <Button
          onClick={() => setMotion(motion === "reduce" ? "full" : "reduce")}
        >
          {motion === "reduce" ? t("motion.full") : t("motion.economy")}
        </Button>
      </div>
      {reducedBySystem ? <p>{t("motion.reduced")}</p> : null}
      <p className="hint">{t("motion.fpsNote")}</p>
      <PrivacyMark label={t("privacy.mark")} />
      <TextField
        id="gallery-phone"
        label={t("field.phone")}
        value={phone}
        inputMode="tel"
        hint={t("field.hintPhone")}
        error={
          phone && !phoneComplete(phone) ? t("field.incomplete") : undefined
        }
        onChange={(value) => setPhone(maskPhone(value))}
      />
      <TextField
        id="gallery-bik"
        label={t("field.bik")}
        value={bik}
        inputMode="numeric"
        hint={t("field.hintBik")}
        error={bik && !bikComplete(bik) ? t("field.incomplete") : undefined}
        onChange={(value) => setBik(maskBik(value))}
      />
      <TextField
        id="gallery-account"
        label={t("field.account")}
        value={account}
        inputMode="numeric"
        hint={t("field.hintAccount")}
        error={
          account && !accountComplete(account)
            ? t("field.incomplete")
            : undefined
        }
        onChange={(value) => setAccount(maskAccount(value))}
      />
      <SelectField
        id="gallery-ecc"
        label={t("select.ecc")}
        value={ecc}
        onChange={setEcc}
        options={[
          { value: "l", label: t("select.l") },
          { value: "m", label: t("select.m") },
          { value: "q", label: t("select.q") },
          { value: "h", label: t("select.h") },
        ]}
      />
      <SwitchField
        label={t("switch.simple")}
        hint={t("switch.simpleHint")}
        checked={simple}
        onChange={setSimple}
      />
      <Warning title={t("warn.scanTitle")}>{t("warn.scanBody")}</Warning>
      <NoticeBanner>{t("mode.banner")}</NoticeBanner>
      <HelpTip
        label={t("help.open")}
        title={t("help.scanTitle")}
        href="/help/#scan"
      >
        {t("help.scanBody")}
      </HelpTip>
      <DataTable
        caption={t("table.caption")}
        columns={[t("field.name"), t("table.version"), t("table.status")]}
        rows={[]}
        empty={t("table.empty")}
      />
      <div className="cluster">
        <Button onClick={() => setStatus("loading")}>
          {t("status.loading")}
        </Button>
        <Button onClick={() => setStatus("error")}>{t("status.error")}</Button>
        <Button onClick={() => setStatus("empty")}>{t("status.empty")}</Button>
      </div>
      {status !== "ready" ? (
        <StatusBlock
          kind={status}
          title={t(`status.${status}`)}
          action={status === "error" ? t("status.retry") : undefined}
          onAction={status === "error" ? () => setStatus("ready") : undefined}
        />
      ) : null}
      <Button onClick={() => setOpen(true)}>{t("modal.open")}</Button>
      <Modal
        title={t("modal.title")}
        open={open}
        closeLabel={t("modal.close")}
        onClose={() => setOpen(false)}
      >
        <p>{t("modal.body")}</p>
      </Modal>
      <Button onClick={() => setToast(t("toast.message"))}>
        {t("toast.show")}
      </Button>
      <ToastRegion
        message={toast}
        dismissLabel={t("toast.dismiss")}
        onDismiss={() => setToast(null)}
      />
    </div>
  );
}

export type ScreenId =
  | "landing"
  | "editor"
  | "lab"
  | "account"
  | "builder"
  | "analytics"
  | "help"
  | "gallery"
  | "scan"
  | "barcode"
  | "card"
  | "reviews";

export function screenFromPath(path: string): ScreenId {
  if (path.endsWith("/editor")) return "editor";
  if (path.endsWith("/lab")) return "lab";
  if (path.endsWith("/account")) return "account";
  if (path.endsWith("/builder")) return "builder";
  if (path.endsWith("/analytics")) return "analytics";
  if (path.endsWith("/help")) return "help";
  if (path.endsWith("/gallery")) return "gallery";
  if (path.endsWith("/scan")) return "scan";
  if (path.endsWith("/barcode")) return "barcode";
  if (path.endsWith("/card")) return "card";
  if (path.endsWith("/reviews")) return "reviews";
  return "landing";
}
