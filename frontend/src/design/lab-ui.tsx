import { useEffect, useRef, useState } from "react";

import type { WifiFormat } from "../qr/wifi-sheet";
import { wifiCardFits, wifiSheet } from "../qr/wifi-sheet";
import { useI18n } from "../i18n/I18nProvider";
import { encodeMatrix } from "../qr/matrix";
import { assess, type LabReport } from "../qr/lab";
import { provisional } from "../qr/provisional";
import { defaultStyle, svgMarkup } from "../qr/render";
import { IconWarning, SelectField, SwitchField, Warning } from "./ui";

export function reasonText(t: (key: string) => string, code: string): string {
  if (code === "inversion") {
    return t("lab.reasonInversion");
  }
  if (code === "contrast") {
    return t("lab.reasonContrast");
  }
  if (code === "gradient") {
    return t("lab.reasonGradient");
  }
  if (code === "logo") {
    return t("lab.reasonLogo");
  }
  if (code === "module") {
    return t("lab.reasonModule");
  }
  if (code === "quiet") {
    return t("lab.reasonQuiet");
  }
  if (code === "version") {
    return t("lab.reasonVersion");
  }
  if (code === "fill") {
    return t("lab.reasonFill");
  }
  return t("lab.reasonEcc");
}

export function HelpLinks() {
  const { t } = useI18n();
  return (
    <p className="hint">
      <a href="/help/#scan">{t("lab.helpScan")}</a>
      {" · "}
      <a href="/help/#print">{t("lab.helpPrint")}</a>
      {" · "}
      <a href="/help/#size">{t("lab.helpSize")}</a>
    </p>
  );
}

export function ScoreBlock({
  report,
  compact = false,
}: {
  report: LabReport | null;
  compact?: boolean;
}) {
  const { t } = useI18n();
  if (!report) {
    return <p className="stamp">{t("editor.versionEmpty")}</p>;
  }
  return (
    <div className="stack">
      <p className="stamp">
        {t("lab.score")}: {report.score}
      </p>
      {compact ? null : (
        <p className="stamp">
          {t("lab.recommended")}: {report.recommendedSideMm}
        </p>
      )}
      {compact ? null : (
        <p className="stamp">
          {t("lab.module")}: {report.moduleMm}
        </p>
      )}
      {report.reasons.length === 0 ? (
        <p>{t("lab.ok")}</p>
      ) : (
        <ul className="reason-list">
          {report.reasons.map((code) => (
            <li key={code}>
              <Warning title={t("warn.scanTitle")}>
                {reasonText(t, code)}
              </Warning>
            </li>
          ))}
        </ul>
      )}
      {report.pixelsCapped ? <p>{t("lab.pixelsCapped")}</p> : null}
    </div>
  );
}

const PLAIN = {
  foreground: "#000000",
  background: "#ffffff",
  gradientTo: null,
  logoScale: 0,
  transparent: false,
};

export function referenceReports() {
  const text = "https://example.com";
  return {
    good: assess(encodeMatrix(text), PLAIN),
    contrast: assess(encodeMatrix(text), { ...PLAIN, foreground: "#999999" }),
    logo: assess(encodeMatrix(text, "M", true), { ...PLAIN, logoScale: 0.6 }),
    module: assess(encodeMatrix(text), PLAIN, { distanceMm: 300, sideMm: 8 }),
  };
}

export function ReferenceTable() {
  const { t } = useI18n();
  const reports = referenceReports();
  const rows = [
    [t("lab.caseGood"), reports.good],
    [t("lab.caseContrast"), reports.contrast],
    [t("lab.caseLogo"), reports.logo],
    [t("lab.caseModule"), reports.module],
  ] as const;
  return (
    <table>
      <caption>{t("lab.reference")}</caption>
      <thead>
        <tr>
          <th scope="col">{t("lab.check")}</th>
          <th scope="col">{t("lab.score")}</th>
          <th scope="col">{t("lab.result")}</th>
        </tr>
      </thead>
      <tbody>
        {rows.map(([name, report]) => (
          <tr key={name}>
            <th scope="row">{name}</th>
            <td>{report.score}</td>
            <td>
              {report.reasons.length === 0 ? (
                t("lab.ok")
              ) : (
                <span className="lab-status">
                  <IconWarning />
                  {`${t("lab.warn")}: ${report.reasons.map((code) => reasonText(t, code)).join(" ")}`}
                </span>
              )}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

export function FlyerPreview({ markup }: { markup: string }) {
  const { t } = useI18n();
  return (
    <figure className="flyer" aria-label={t("lab.flyer")}>
      <figcaption>{t("lab.flyer")}</figcaption>
      <div className="flyer-sheet">
        <div
          className="flyer-bleed"
          style={{ padding: `${provisional.bleedMm}mm` }}
        >
          {markup ? <div dangerouslySetInnerHTML={{ __html: markup }} /> : null}
        </div>
      </div>
      <p className="hint">
        {t("lab.bleed")}: {provisional.bleedMm}
      </p>
      <p className="hint">{t("lab.vector")}</p>
      <p className="hint">{t("lab.cmyk")}</p>
    </figure>
  );
}

export function VCardPreview({
  name,
  phone,
  email,
  heavy,
}: {
  name: string;
  phone: string;
  email: string;
  heavy: boolean;
}) {
  const { t } = useI18n();
  const card = (
    <div className="phone-card">
      <strong>{name || t("editor.fieldName")}</strong>
      <p>{phone}</p>
      <p>{email}</p>
    </div>
  );
  return (
    <div className="stack">
      <p>{t("lab.vcardApprox")}</p>
      {heavy ? (
        <Warning title={t("warn.scanTitle")}>{t("lab.vcardHeavy")}</Warning>
      ) : null}
      <div className="phone-row">
        <figure>
          <figcaption>{t("lab.ios")}</figcaption>
          {card}
        </figure>
        <figure>
          <figcaption>{t("lab.android")}</figcaption>
          {card}
        </figure>
      </div>
    </div>
  );
}

export function WifiCard({
  markup,
  ssid,
  password,
  showPassword,
  onShowPassword,
  format = "a6",
  onFormat,
}: {
  markup: string;
  ssid: string;
  password: string;
  showPassword: boolean;
  onShowPassword: (value: boolean) => void;
  format?: WifiFormat;
  onFormat?: (value: WifiFormat) => void;
}) {
  const { t } = useI18n();
  const sheet = wifiSheet(format);
  const fits = wifiCardFits(format);
  return (
    <figure
      className={`wifi-card wifi-sheet wifi-sheet-${format}`}
      style={{ ["--qr-side" as string]: `${sheet.qrSideMm}mm` }}
      aria-label={t("lab.wifiOpen")}
    >
      <p className="wifi-call">{t("lab.wifiOpen")}</p>
      {markup ? (
        <div
          className="wifi-mark"
          dangerouslySetInnerHTML={{ __html: markup }}
        />
      ) : null}
      <p>{ssid}</p>
      {showPassword ? <p>{password}</p> : null}
      <div className="wifi-tools stack">
        <SwitchField
          label={t("lab.wifiShow")}
          checked={showPassword}
          onChange={onShowPassword}
        />
        <SelectField
          id="wifi-format"
          label={t("wifi.format")}
          value={format}
          onChange={(value) => onFormat?.(value as WifiFormat)}
          options={[
            { value: "a6", label: "A6" },
            { value: "a5", label: "A5" },
          ]}
        />
        <p>{fits ? t("wifi.fits") : t("wifi.overflow")}</p>
        <button type="button" className="btn" onClick={() => window.print()}>
          {t("wifi.print")}
        </button>
      </div>
    </figure>
  );
}

export function CameraCheck({ expected }: { expected: string }) {
  const { t } = useI18n();
  const videoRef = useRef<HTMLVideoElement>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const [status, setStatus] = useState<
    "idle" | "live" | "match" | "miss" | "denied"
  >("idle");

  function stop() {
    streamRef.current?.getTracks().forEach((track) => track.stop());
    streamRef.current = null;
    setStatus("idle");
  }

  useEffect(() => stop, []);

  async function start() {
    setStatus("live");
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: false,
        video: { facingMode: "environment" },
      });
      streamRef.current = stream;
      const video = videoRef.current;
      if (!video) {
        return;
      }
      video.srcObject = stream;
      await new Promise((resolve) => {
        requestAnimationFrame(() => resolve(undefined));
      });
      await video.play();
      const canvas = document.createElement("canvas");
      const tick = async () => {
        if (!streamRef.current || video.readyState < 2) {
          if (streamRef.current) {
            requestAnimationFrame(() => void tick());
          }
          return;
        }
        canvas.width = video.videoWidth || 320;
        canvas.height = video.videoHeight || 240;
        const context = canvas.getContext("2d");
        if (!context) {
          return;
        }
        context.drawImage(video, 0, 0);
        const frame = context.getImageData(0, 0, canvas.width, canvas.height);
        const text = await readFrame(canvas, frame);
        if (text === expected) {
          setStatus("match");
        } else if (text) {
          setStatus("miss");
        }
        if (streamRef.current) {
          requestAnimationFrame(() => void tick());
        }
      };
      requestAnimationFrame(() => void tick());
    } catch {
      stop();
      setStatus("denied");
    }
  }

  const note =
    status === "match"
      ? t("lab.cameraMatch")
      : status === "miss"
        ? t("lab.cameraMiss")
        : status === "denied"
          ? t("lab.cameraDenied")
          : t("lab.cameraWait");

  return (
    <div className="stack">
      <button
        type="button"
        className="btn"
        onClick={() => (status === "live" ? stop() : void start())}
      >
        {status === "live" ? t("lab.cameraStop") : t("lab.camera")}
      </button>
      <p>{note}</p>
      <video
        ref={videoRef}
        className="camera-view"
        hidden={status !== "live" && status !== "match" && status !== "miss"}
        muted
        playsInline
        aria-label={t("lab.camera")}
      >
        <track
          kind="captions"
          srcLang="ru"
          label={t("lab.camera")}
          src="data:text/vtt,WEBVTT"
        />
      </video>
    </div>
  );
}

type Frame = ImageData;

async function readFrame(
  canvas: HTMLCanvasElement,
  frame: Frame,
): Promise<string | null> {
  const host = window as unknown as {
    BarcodeDetector?: new (options: { formats: string[] }) => {
      detect: (
        source: HTMLCanvasElement,
      ) => Promise<Array<{ rawValue?: string }>>;
    };
  };
  if (host.BarcodeDetector) {
    const found = await new host.BarcodeDetector({
      formats: ["qr_code"],
    }).detect(canvas);
    return found[0]?.rawValue ?? null;
  }
  const jsQR = (await import("jsqr")).default;
  return jsQR(frame.data, frame.width, frame.height)?.data ?? null;
}

export function flatMarkup(
  matrix: Parameters<typeof svgMarkup>[0] | null,
): string {
  if (!matrix) {
    return "";
  }
  return svgMarkup(matrix, defaultStyle(), 512);
}
