import { useEffect, useState } from "react";
import { useI18n } from "../i18n/I18nProvider";
import { maskPhone } from "./masks";
import { reviewStyle } from "../qr/checks";
import { encodeMatrix, type EccName } from "../qr/matrix";
import {
  PRIVATE_KINDS,
  buildPayload,
  type PayloadFields,
} from "../qr/payloads";
import {
  defaultStyle,
  exportCore,
  svgMarkup,
  webpFromCanvas,
  type DrawStyle,
} from "../qr/render";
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
  | "payment";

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
  const [markup, setMarkup] = useState("");
  const [version, setVersion] = useState<number | null>(null);
  const [fill, setFill] = useState<number | null>(null);
  const [warnings, setWarnings] = useState<string[]>([]);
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
    const fields: PayloadFields = { ...values };
    if (kind === "wifi") {
      fields.hidden = hidden;
    }
    return fields;
  }

  useEffect(() => {
    let cancelled = false;
    void (async () => {
      try {
        const text = await buildPayload(kind, payloadFields());
        const matrix = encodeMatrix(text, logo ? "H" : ecc, Boolean(logo));
        if (cancelled) {
          return;
        }
        setMarkup(svgMarkup(matrix, style, 512));
        setVersion(matrix.version);
        setFill(Math.round((matrix.usedBits / matrix.capacityBits) * 100));
        setWarnings(reviewStyle(style));
        setError("");
      } catch {
        if (!cancelled) {
          setMarkup("");
          setVersion(null);
          setFill(null);
          setWarnings([]);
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
  ]);

  async function downloadLocal() {
    setError("");
    setNotice("");
    try {
      const text = await buildPayload(kind, payloadFields());
      const matrix = encodeMatrix(text, logo ? "H" : ecc, Boolean(logo));
      if (format === "webp") {
        saveBlob(await webpFromCanvas(matrix, style, 512), "code.webp");
        return;
      }
      if (format === "jpg" || format === "gif" || format === "zip") {
        const pack = await import("../qr/render-pack");
        saveBytes(
          pack.exportPacked(matrix, style, format, 512),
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
        exportCore(matrix, style, core, 512),
        `code.${core}`,
        MIME[core],
      );
    } catch {
      setError(t("editor.error"));
    }
  }

  async function downloadServer() {
    setError("");
    const response = await fetch("/api/v1/render", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        kind,
        fields: payloadFields(),
        ecc,
        format,
        pixels: 512,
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
    saveBlob(await response.blob(), `code.${format}`);
  }

  async function copyEmbed() {
    if (!markup) {
      return;
    }
    await navigator.clipboard.writeText(markup);
    setNotice(t("editor.copied"));
  }

  const privateKind = PRIVATE_KINDS.has(kind);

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
            { value: "payment", label: t("editor.kindPayment") },
          ]}
        />
        <KindFields
          kind={kind}
          values={values}
          hidden={hidden}
          onHidden={setHidden}
          onChange={setField}
        />
        {kind === "mark" ? <p>{t("editor.disclaimerMark")}</p> : null}
        {kind === "payment" ? <p>{t("editor.disclaimerPayment")}</p> : null}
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
        {warnings.includes("contrast") ? (
          <Warning title={t("warn.scanTitle")}>
            {t("editor.warningContrast")}
          </Warning>
        ) : null}
        {warnings.includes("gradient") ? (
          <Warning title={t("warn.scanTitle")}>
            {t("editor.warningGradient")}
          </Warning>
        ) : null}
        {warnings.includes("logo") ? (
          <Warning title={t("warn.scanTitle")}>
            {t("editor.warningLogo")}
          </Warning>
        ) : null}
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
        <Button variant="primary" block onClick={() => void downloadLocal()}>
          {t("editor.download")}
        </Button>
        <Button onClick={() => void copyEmbed()}>{t("editor.embed")}</Button>
        {privateKind ? null : (
          <Button onClick={() => void downloadServer()}>
            {t("editor.serverDownload")}
          </Button>
        )}
        {error ? <p role="alert">{error}</p> : null}
        {notice ? <p role="status">{notice}</p> : null}
      </div>
      <figure className="stage" aria-label={t("editor.stageCaption")}>
        {markup ? (
          <div dangerouslySetInnerHTML={{ __html: markup }} />
        ) : (
          <div className="stage-sheet" />
        )}
      </figure>
    </div>
  );
}

function KindFields({
  kind,
  values,
  hidden,
  onHidden,
  onChange,
}: {
  kind: Kind;
  values: Record<string, string>;
  hidden: boolean;
  onHidden: (value: boolean) => void;
  onChange: (key: string, value: string) => void;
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
        {text("f-pass", "password", t("editor.fieldPassword"))}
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
        {text("f-org", "org", t("editor.fieldOrg"))}
        {text("f-title", "title", t("editor.fieldTitle"))}
        {text("f-phone", "phone", t("field.phone"), "tel")}
        {text("f-email", "email", t("editor.fieldEmail"))}
        {text("f-site", "site", t("editor.fieldSite"))}
        {text("f-address", "address", t("editor.fieldAddress"))}
        {text("f-note", "note", t("editor.fieldNote"))}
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
          ]}
        />
        {text("f-value", "value", t("editor.fieldValue"))}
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
