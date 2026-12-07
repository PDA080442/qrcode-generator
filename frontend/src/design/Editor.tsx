import { useEffect, useState } from "react";

import { api, loadSession } from "../account/api";
import { useI18n } from "../i18n/I18nProvider";
import { maskPhone } from "./masks";
import { GostFields, gostIssueText } from "./GostFields";
import { assess, isPrintFormat, type LabReport } from "../qr/lab";
import { validateGost } from "../qr/gost";
import { encodeMatrix, type EccName, type QrMatrix } from "../qr/matrix";
import {
  PRIVATE_KINDS,
  buildPayload,
  type PayloadFields,
} from "../qr/payloads";
import { provisional } from "../qr/provisional";
import {
  defaultStyle,
  exportCore,
  svgMarkup,
  webpFromCanvas,
  type DrawStyle,
} from "../qr/render";
import {
  CameraCheck,
  FlyerPreview,
  HelpLinks,
  ScoreBlock,
  VCardPreview,
  WifiCard,
  flatMarkup,
} from "./lab-ui";
import { StudioPanel } from "./StudioPanel";
import {
  Button,
  NoticeBanner,
  PrivacyMark,
  SelectField,
  SwitchField,
  TextField,
  Warning,
} from "./ui";

type Kind =
  | "url"
  | "text"
  | "vcard"
  | "wifi"
  | "email"
  | "sms"
  | "tel"
  | "geo"
  | "event"
  | "social"
  | "form"
  | "review"
  | "crypto"
  | "gs1"
  | "mark"
  | "payment"
  | "gost";

const MIME: Record<string, string> = {
  svg: "image/svg+xml",
  png: "image/png",
  jpg: "image/jpeg",
  pdf: "application/pdf",
  webp: "image/webp",
  eps: "application/postscript",
  gif: "image/gif",
  zip: "application/zip",
};

function saveBlob(blob: Blob, name: string) {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = name;
  link.click();
  URL.revokeObjectURL(url);
}

function saveBytes(bytes: Uint8Array, name: string, type: string) {
  const copy = new Uint8Array(bytes);
  saveBlob(new Blob([copy.buffer as ArrayBuffer], { type }), name);
}

export function EditorScreen() {
  const { t } = useI18n();
  const [kind, setKind] = useState<Kind>("url");
  const [values, setValues] = useState<Record<string, string>>({
    url: "https://example.com",
  });
  const [hidden, setHidden] = useState(false);
  const [dynamic, setDynamic] = useState(false);
  const [publicUrl, setPublicUrl] = useState("");
  const [simple, setSimple] = useState(true);
  const [ecc, setEcc] = useState<EccName>("M");
  const [format, setFormat] = useState("png");
  const [foreground, setForeground] = useState("#000000");
  const [background, setBackground] = useState("#ffffff");
  const [gradient, setGradient] = useState("");
  const [moduleShape, setModuleShape] = useState<DrawStyle["module"]>("square");
  const [eyeShape, setEyeShape] = useState<DrawStyle["eye"]>("square");
  const [frame, setFrame] = useState("");
  const [transparent, setTransparent] = useState(false);
  const [logo, setLogo] = useState<Uint8Array | null>(null);
  const [logoScale, setLogoScale] = useState(0);
  const [distance, setDistance] = useState(
    String(provisional.defaultDistanceMm),
  );
  const [side, setSide] = useState(String(provisional.defaultPrintSideMm));
  const [present, setPresent] = useState(false);
  const [safe, setSafe] = useState(true);
  const [showWifiPassword, setShowWifiPassword] = useState(false);
  const [wifiFormat, setWifiFormat] = useState<"a5" | "a6">("a6");
  const [gostAck, setGostAck] = useState(false);
  const [markup, setMarkup] = useState("");
  const [matrix, setMatrix] = useState<QrMatrix | null>(null);
  const [report, setReport] = useState<LabReport | null>(null);
  const [expected, setExpected] = useState("");
  const [version, setVersion] = useState<number | null>(null);
  const [fill, setFill] = useState<number | null>(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const style: DrawStyle = {
    ...defaultStyle(),
    foreground,
    background,
    gradientTo: gradient || null,
    module: moduleShape,
    eye: eyeShape,
    frameText: frame.slice(0, 80),
    transparent,
    logoScale: logo ? logoScale || 0.2 : 0,
    logoPng: logo,
  };

  function setField(key: string, value: string) {
    setValues((current) => ({ ...current, [key]: value }));
  }

  function payloadFields(): PayloadFields {
    if (kind === "payment") {
      return { url: String(values.url ?? "") };
    }
    const fields: PayloadFields = { ...values };
    if (kind === "wifi") {
      fields.hidden = hidden;
    }
    if (kind === "vcard" && safe) {
      return {
        name: String(fields.name ?? ""),
        phone: String(fields.phone ?? ""),
        email: String(fields.email ?? ""),
      };
    }
    return fields;
  }

  const printSpec = {
    distanceMm: Number(distance) || provisional.defaultDistanceMm,
    sideMm: Number(side) || provisional.defaultPrintSideMm,
  };
  const activeStyle: DrawStyle = present ? defaultStyle() : style;

  useEffect(() => {
    let cancelled = false;
    void (async () => {
      try {
        const text = await buildPayload(kind, payloadFields());
        const encoded =
          dynamic && publicUrl && !PRIVATE_KINDS.has(kind) ? publicUrl : text;
        const nextMatrix = encodeMatrix(
          encoded,
          logo ? "H" : ecc,
          Boolean(logo),
        );
        const drawn = present ? defaultStyle() : style;
        const nextReport = assess(nextMatrix, drawn, printSpec);
        if (cancelled) {
          return;
        }
        setMatrix(nextMatrix);
        setMarkup(svgMarkup(nextMatrix, drawn, nextReport.pixels));
        setReport(nextReport);
        setExpected(encoded);
        setVersion(nextMatrix.version);
        setFill(
          Math.round((nextMatrix.usedBits / nextMatrix.capacityBits) * 100),
        );
        setError("");
        sessionStorage.setItem(
          "qr_lab_report",
          JSON.stringify({
            score: nextReport.score,
            reasons: nextReport.reasons,
            printAllowed: nextReport.printAllowed,
            recommendedSideMm: nextReport.recommendedSideMm,
            moduleMm: nextReport.moduleMm,
            pixelsCapped: nextReport.pixelsCapped,
          }),
        );
      } catch {
        if (!cancelled) {
          setMarkup("");
          setMatrix(null);
          setReport(null);
          setExpected("");
          setVersion(null);
          setFill(null);
        }
      }
    })();
    return () => {
      cancelled = true;
    };
    // The preview follows the same fields the download uses.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [
    kind,
    values,
    hidden,
    ecc,
    foreground,
    background,
    gradient,
    moduleShape,
    eyeShape,
    frame,
    transparent,
    logo,
    logoScale,
    distance,
    side,
    present,
    safe,
    dynamic,
    publicUrl,
  ]);

  async function saveCloud() {
    setError("");
    setNotice("");
    try {
      const session = await loadSession();
      if (!session.authenticated) {
        setNotice(t("account.needLogin"));
        return;
      }
      const text = await buildPayload(kind, payloadFields());
      const response = await api("/api/v1/codes", {
        method: "POST",
        body: JSON.stringify({
          title: (values.url || values.name || kind).slice(0, 120),
          kind,
          payload: text,
          mode: dynamic ? "dynamic" : "static",
          ecc: logo ? "H" : ecc,
          style: {
            foreground,
            background,
            gradientTo: gradient || null,
            module: moduleShape,
            eye: eyeShape,
            frameText: frame.slice(0, 80),
            transparent,
          },
        }),
      });
      if (!response.ok) {
        setError(t("editor.error"));
        return;
      }
      const saved = (await response.json()) as { payload?: string };
      if (dynamic && saved.payload) {
        setPublicUrl(saved.payload);
      }
      setNotice(t("account.saved"));
    } catch {
      setError(t("editor.error"));
    }
  }

  async function downloadLocal() {
    setError("");
    setNotice("");
    if (dynamic && !PRIVATE_KINDS.has(kind) && !publicUrl) {
      setError(t("editor.dynamicNeedSave"));
      return;
    }
    if (kind === "gost") {
      const verdict = validateGost(payloadFields());
      if (verdict.critical.length) {
        setError(t("gost.blocked"));
        return;
      }
      if (verdict.warnings.length && !gostAck) {
        setError(t("gost.needAck"));
        return;
      }
    }
    try {
      const text =
        dynamic && !PRIVATE_KINDS.has(kind) && publicUrl
          ? publicUrl
          : await buildPayload(kind, payloadFields());
      const nextMatrix = encodeMatrix(text, logo ? "H" : ecc, Boolean(logo));
      const nextReport = assess(nextMatrix, activeStyle, printSpec);
      if (isPrintFormat(format) && !nextReport.printAllowed) {
        setError(t("lab.printBlocked"));
        return;
      }
      if (!nextReport.downloadAllowed) {
        setError(t("lab.printBlocked"));
        return;
      }
      const pixels = nextReport.pixels;
      if (format === "webp") {
        saveBlob(
          await webpFromCanvas(nextMatrix, activeStyle, pixels),
          "code.webp",
        );
        return;
      }
      if (format === "jpg" || format === "gif" || format === "zip") {
        const pack = await import("../qr/render-pack");
        saveBytes(
          pack.exportPacked(nextMatrix, activeStyle, format, pixels),
          `code.${format}`,
          MIME[format],
        );
        return;
      }
      const core =
        format === "svg" || format === "pdf" || format === "eps"
          ? format
          : "png";
      saveBytes(
        exportCore(nextMatrix, activeStyle, core, pixels),
        `code.${core}`,
        MIME[core],
      );
    } catch {
      setError(t("editor.error"));
    }
  }

  async function downloadServer() {
    setError("");
    if (dynamic && !publicUrl) {
      setError(t("editor.dynamicNeedSave"));
      return;
    }
    if (report && isPrintFormat(format) && !report.printAllowed) {
      setError(t("lab.printBlocked"));
      return;
    }
    const response = await fetch("/api/v1/render", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        kind: dynamic && publicUrl ? "url" : kind,
        fields: dynamic && publicUrl ? { url: publicUrl } : payloadFields(),
        ecc,
        format,
        pixels: report?.pixels ?? 512,
        print: printSpec,
        style: present
          ? {
              foreground: "#000000",
              background: "#ffffff",
              gradientTo: null,
              module: "square",
              eye: "square",
              frameText: "",
              transparent: false,
            }
          : {
              foreground,
              background,
              gradientTo: gradient || null,
              module: moduleShape,
              eye: eyeShape,
              frameText: frame.slice(0, 80),
              transparent,
            },
      }),
    });
    if (!response.ok) {
      setError(t("editor.error"));
      return;
    }
    saveBlob(await response.blob(), `code.${format}`);
  }

  async function copyEmbed() {
    if (dynamic && publicUrl) {
      const embed = publicUrl.replace("/r/", "/e/");
      await navigator.clipboard.writeText(
        `<iframe src="${embed}" title="QR" width="240" height="240"></iframe>`,
      );
      setNotice(t("editor.copied"));
      return;
    }
    if (!markup) {
      return;
    }
    await navigator.clipboard.writeText(markup);
    setNotice(t("editor.copied"));
  }

  const privateKind = PRIVATE_KINDS.has(kind);
  const gostVerdict = kind === "gost" ? validateGost(payloadFields()) : null;
  const gostBlocked = Boolean(
    gostVerdict &&
    (gostVerdict.critical.length > 0 ||
      (gostVerdict.warnings.length > 0 && !gostAck)),
  );

  return (
    <div className="editor">
      <div className="editor-primary stack">
        <h1>{t("editor.title")}</h1>
        <p>{t("editor.lead")}</p>
        <PrivacyMark label={t("privacy.mark")} />
        <SwitchField
          label={t("mode.label")}
          checked={dynamic}
          onChange={setDynamic}
          hint={dynamic ? t("mode.dynamic") : t("mode.static")}
        />
        {dynamic ? <NoticeBanner>{t("mode.banner")}</NoticeBanner> : null}
        {dynamic && publicUrl ? (
          <p>
            {t("account.scannerLink")} {publicUrl}
          </p>
        ) : null}
        <SelectField
          id="code-kind"
          label={t("editor.kind")}
          value={kind}
          onChange={(value) => setKind(value as Kind)}
          options={[
            { value: "url", label: t("editor.kindUrl") },
            { value: "text", label: t("editor.kindText") },
            { value: "vcard", label: t("editor.kindVcard") },
            { value: "wifi", label: t("editor.kindWifi") },
            { value: "email", label: t("editor.kindEmail") },
            { value: "sms", label: t("editor.kindSms") },
            { value: "tel", label: t("editor.kindTel") },
            { value: "geo", label: t("editor.kindGeo") },
            { value: "event", label: t("editor.kindEvent") },
            { value: "social", label: t("editor.kindSocial") },
            { value: "form", label: t("editor.kindForm") },
            { value: "review", label: t("editor.kindReview") },
            { value: "crypto", label: t("editor.kindCrypto") },
            { value: "gs1", label: t("editor.kindGs1") },
            { value: "mark", label: t("editor.kindMark") },
            { value: "gost", label: t("editor.kindGost") },
            { value: "payment", label: t("editor.kindPayment") },
          ]}
        />
        {kind === "vcard" ? (
          <SwitchField
            label={t("lab.safeFields")}
            checked={safe}
            onChange={setSafe}
          />
        ) : null}
        {kind === "gost" && gostVerdict ? (
          <GostFields
            values={values}
            issues={[...gostVerdict.critical, ...gostVerdict.warnings]}
            onChange={setField}
          />
        ) : (
          <KindFields
            kind={kind}
            values={values}
            hidden={hidden}
            onHidden={setHidden}
            onChange={setField}
            safe={safe}
          />
        )}
        {kind === "mark" ? <p>{t("editor.disclaimerMark")}</p> : null}
        {kind === "payment" ? (
          <div className="stack">
            <p>{t("editor.disclaimerPayment")}</p>
            <p>{t("editor.disclaimerSbpScan")}</p>
            <p>
              <a href="/help/#sbp">{t("help.sbpTitle")}</a>
            </p>
          </div>
        ) : null}
        {kind === "gost" && gostVerdict ? (
          <section className="stack">
            <h2>{t("gost.instructionTitle")}</h2>
            <p>{t("gost.instruction")}</p>
            <p>
              <a href="/help/#gost">{t("help.gostTitle")}</a>
            </p>
            {gostVerdict.critical.length ? (
              <p role="alert">{t("gost.blocked")}</p>
            ) : null}
            {gostVerdict.warnings.map((issue) => (
              <p key={`${issue.field}-${issue.code}`} role="status">
                {gostIssueText(t, issue.code)}
              </p>
            ))}
            {gostVerdict.warnings.length && !gostVerdict.critical.length ? (
              <SwitchField
                label={t("gost.ack")}
                checked={gostAck}
                onChange={setGostAck}
              />
            ) : null}
            <p>{t("gost.private")}</p>
          </section>
        ) : null}
        <SwitchField
          label={t("switch.simple")}
          hint={t("switch.simpleHint")}
          checked={simple}
          onChange={setSimple}
        />
        {simple ? null : (
          <div className="stack">
            <SelectField
              id="template"
              label={t("editor.template")}
              value="custom"
              onChange={(value) => {
                if (value === "plain") {
                  setForeground("#000000");
                  setBackground("#ffffff");
                  setGradient("");
                }
                if (value === "ink") {
                  setForeground("#0E3B66");
                  setBackground("#F5F9FF");
                  setGradient("");
                }
              }}
              options={[
                { value: "custom", label: t("editor.template") },
                { value: "plain", label: t("editor.templatePlain") },
                { value: "ink", label: t("editor.templateInk") },
              ]}
            />
            <TextField
              id="fg"
              label={t("editor.foreground")}
              value={foreground}
              onChange={setForeground}
            />
            <TextField
              id="bg"
              label={t("editor.background")}
              value={background}
              onChange={setBackground}
            />
            <TextField
              id="grad"
              label={t("editor.gradient")}
              value={gradient}
              onChange={setGradient}
            />
            <SelectField
              id="module"
              label={t("editor.module")}
              value={moduleShape}
              onChange={(value) => setModuleShape(value as DrawStyle["module"])}
              options={[
                { value: "square", label: t("editor.square") },
                { value: "rounded", label: t("editor.rounded") },
                { value: "dot", label: t("editor.dot") },
              ]}
            />
            <SelectField
              id="eye"
              label={t("editor.eye")}
              value={eyeShape}
              onChange={(value) => setEyeShape(value as DrawStyle["eye"])}
              options={[
                { value: "square", label: t("editor.square") },
                { value: "rounded", label: t("editor.rounded") },
                { value: "circle", label: t("editor.circle") },
              ]}
            />
            <TextField
              id="frame"
              label={t("editor.frame")}
              value={frame}
              onChange={setFrame}
            />
            <SwitchField
              label={t("editor.transparent")}
              checked={transparent}
              onChange={setTransparent}
            />
            <label className="field">
              <span>{t("editor.logo")}</span>
              <input
                type="file"
                accept="image/png"
                onChange={(event) => {
                  const file = event.target.files?.[0];
                  if (!file) {
                    setLogo(null);
                    setLogoScale(0);
                    return;
                  }
                  void file.arrayBuffer().then((buffer) => {
                    const bytes = new Uint8Array(buffer).slice(0, 512000);
                    setLogo(bytes);
                    setLogoScale(0.2);
                    setEcc("H");
                  });
                }}
              />
            </label>
          </div>
        )}
        <SelectField
          id="ecc"
          label={t("editor.ecc")}
          value={logo ? "H" : ecc}
          onChange={(value) => setEcc(value as EccName)}
          options={[
            { value: "L", label: "L" },
            { value: "M", label: "M" },
            { value: "Q", label: "Q" },
            { value: "H", label: "H" },
          ]}
        />
        <p className="stamp">
          {t("editor.versionLabel")}: {version ?? t("editor.versionEmpty")}
        </p>
        <p className="stamp">
          {t("editor.fill")}:{" "}
          {fill === null ? t("editor.versionEmpty") : `${fill}%`}
        </p>
        <p className="stamp">
          {privateKind ? t("editor.privateMode") : t("editor.serverMode")}
        </p>
        <TextField
          id="distance"
          label={t("lab.distance")}
          value={distance}
          inputMode="numeric"
          onChange={setDistance}
        />
        <TextField
          id="side"
          label={t("lab.side")}
          value={side}
          inputMode="numeric"
          onChange={setSide}
        />
        <SwitchField
          label={t("lab.present")}
          hint={t("lab.presentHint")}
          checked={present}
          onChange={setPresent}
        />
        <ScoreBlock report={report} compact />
        <p>{t("lab.notGuarantee")}</p>
        <SelectField
          id="format"
          label={t("editor.format")}
          value={format}
          onChange={setFormat}
          options={[
            "png",
            "jpg",
            "svg",
            "pdf",
            "webp",
            "eps",
            "gif",
            "zip",
          ].map((item) => ({
            value: item,
            label: item.toUpperCase(),
          }))}
        />
        <Button
          variant="primary"
          block
          disabled={gostBlocked}
          onClick={() => void downloadLocal()}
        >
          {t("editor.download")}
        </Button>
        {privateKind ? null : (
          <Button onClick={() => void saveCloud()}>
            {t("account.saveCloud")}
          </Button>
        )}
        <Button onClick={() => void copyEmbed()}>{t("editor.embed")}</Button>
        {privateKind ? null : (
          <Button onClick={() => void downloadServer()}>
            {t("editor.serverDownload")}
          </Button>
        )}
        {error ? (
          <div role="alert">
            <Warning title={t("warn.scanTitle")}>{error}</Warning>
          </div>
        ) : null}
        {notice ? <p role="status">{notice}</p> : null}
      </div>
      <div className="editor-side stack">
        <figure
          className={present ? "stage stage-present" : "stage"}
          aria-label={t("editor.stageCaption")}
        >
          {markup ? (
            <div dangerouslySetInnerHTML={{ __html: markup }} />
          ) : (
            <div className="stage-sheet" />
          )}
        </figure>
        <StudioPanel matrix={matrix} logoScale={logoScale} />
        {report ? (
          <p className="stamp">
            {t("lab.recommended")}: {report.recommendedSideMm}.{" "}
            {t("lab.module")}: {report.moduleMm}
          </p>
        ) : null}
        <FlyerPreview markup={markup} />
        <HelpLinks />
        {kind === "vcard" ? (
          <VCardPreview
            name={values.name ?? ""}
            phone={values.phone ?? ""}
            email={values.email ?? ""}
            heavy={Boolean(
              report?.reasons.some(
                (code) => code === "version" || code === "fill",
              ),
            )}
          />
        ) : null}
        {kind === "wifi" ? (
          <WifiCard
            markup={flatMarkup(matrix)}
            ssid={values.ssid ?? ""}
            password={values.password ?? ""}
            showPassword={showWifiPassword}
            onShowPassword={setShowWifiPassword}
            format={wifiFormat}
            onFormat={setWifiFormat}
          />
        ) : null}
        {expected ? <CameraCheck expected={expected} /> : null}
      </div>
    </div>
  );
}

function KindFields({
  kind,
  values,
  hidden,
  onHidden,
  onChange,
  safe,
}: {
  kind: Kind;
  values: Record<string, string>;
  hidden: boolean;
  onHidden: (value: boolean) => void;
  onChange: (key: string, value: string) => void;
  safe: boolean;
}) {
  const { t } = useI18n();
  const text = (
    id: string,
    key: string,
    label: string,
    mode?: "text" | "numeric" | "tel",
  ) => (
    <TextField
      id={id}
      label={label}
      value={values[key] ?? ""}
      inputMode={mode}
      onChange={(value) =>
        onChange(key, mode === "tel" ? maskPhone(value) : value)
      }
    />
  );
  if (kind === "text" || kind === "mark") {
    return text("f-text", "text", t("editor.fieldText"));
  }
  if (
    kind === "url" ||
    kind === "form" ||
    kind === "review" ||
    kind === "payment"
  ) {
    return text("f-url", "url", t("editor.fieldUrl"));
  }
  if (kind === "wifi") {
    return (
      <>
        {text("f-ssid", "ssid", t("editor.fieldSsid"))}
        <TextField
          id="f-pass"
          label={t("editor.fieldPassword")}
          value={values.password ?? ""}
          type="password"
          onChange={(value) => onChange("password", value)}
        />
        <SelectField
          id="f-sec"
          label={t("editor.fieldSecurity")}
          value={values.security || "WPA"}
          onChange={(value) => onChange("security", value)}
          options={[
            { value: "WPA", label: "WPA" },
            { value: "WEP", label: "WEP" },
            { value: "nopass", label: "nopass" },
          ]}
        />
        <SwitchField
          label={t("editor.fieldHidden")}
          checked={hidden}
          onChange={onHidden}
        />
      </>
    );
  }
  if (kind === "vcard") {
    return (
      <>
        {text("f-name", "name", t("editor.fieldName"))}
        {text("f-phone", "phone", t("field.phone"), "tel")}
        {text("f-email", "email", t("editor.fieldEmail"))}
        {safe ? null : text("f-org", "org", t("editor.fieldOrg"))}
        {safe ? null : text("f-title", "title", t("editor.fieldTitle"))}
        {safe ? null : text("f-site", "site", t("editor.fieldSite"))}
        {safe ? null : text("f-address", "address", t("editor.fieldAddress"))}
        {safe ? null : text("f-note", "note", t("editor.fieldNote"))}
      </>
    );
  }
  if (kind === "email") {
    return (
      <>
        {text("f-email", "email", t("editor.fieldEmail"))}
        {text("f-subject", "subject", t("editor.fieldSubject"))}
        {text("f-body", "body", t("editor.fieldBody"))}
      </>
    );
  }
  if (kind === "sms") {
    return (
      <>
        {text("f-phone", "phone", t("field.phone"), "tel")}
        {text("f-body", "body", t("editor.fieldBody"))}
      </>
    );
  }
  if (kind === "tel") {
    return text("f-phone", "phone", t("field.phone"), "tel");
  }
  if (kind === "geo") {
    return (
      <>
        {text("f-lat", "lat", t("editor.fieldLat"))}
        {text("f-lon", "lon", t("editor.fieldLon"))}
      </>
    );
  }
  if (kind === "event") {
    return (
      <>
        {text("f-summary", "summary", t("editor.fieldSummary"))}
        {text("f-start", "start", t("editor.fieldStart"))}
        {text("f-end", "end", t("editor.fieldEnd"))}
        {text("f-location", "location", t("editor.fieldLocation"))}
        {text("f-description", "description", t("editor.fieldDescription"))}
      </>
    );
  }
  if (kind === "social") {
    return (
      <>
        <SelectField
          id="f-preset"
          label={t("editor.fieldPreset")}
          value={values.preset || "telegram"}
          onChange={(value) => onChange("preset", value)}
          options={[
            { value: "vk", label: "VK" },
            { value: "telegram", label: "Telegram" },
            { value: "whatsapp", label: "WhatsApp" },
            { value: "instagram", label: "Instagram" },
            { value: "youtube", label: "YouTube" },
            { value: "viber", label: "Viber" },
            { value: "max", label: "MAX" },
            { value: "discord", label: "Discord" },
            { value: "rutube", label: "Rutube" },
            { value: "vkvideo", label: "VK Video" },
            { value: "cz", label: t("editor.presetCz") },
          ]}
        />
        {text("f-value", "value", t("editor.fieldValue"))}
        {["vk", "telegram", "whatsapp", "max", "rutube", "vkvideo"].includes(
          values.preset || "telegram",
        ) ? (
          <p>{t("editor.disclaimerPreset")}</p>
        ) : null}
        {(values.preset || "") === "cz" ? (
          <p>{t("editor.disclaimerCz")}</p>
        ) : null}
      </>
    );
  }
  if (kind === "crypto") {
    return (
      <>
        <SelectField
          id="f-coin"
          label={t("editor.fieldCoin")}
          value={values.coin || "bitcoin"}
          onChange={(value) => onChange("coin", value)}
          options={[
            { value: "bitcoin", label: "Bitcoin" },
            { value: "ethereum", label: "Ethereum" },
          ]}
        />
        {text("f-wallet", "address", t("editor.fieldWallet"))}
      </>
    );
  }
  return (
    <>
      {text("f-gtin", "gtin", t("editor.fieldGtin"), "numeric")}
      {text("f-batch", "batch", t("editor.fieldBatch"))}
      {text("f-serial", "serial", t("editor.fieldSerial"))}
    </>
  );
}
