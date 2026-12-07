import { useEffect, useRef, useState } from "react";

import { useI18n } from "../i18n/I18nProvider";
import { barcodeSymbologies, encodeBarcode } from "../qr/barcode";
import { buildPayload } from "../qr/payloads";
import { provisional } from "../qr/provisional";
import { reviewTargets, routeReview } from "../qr/reviews";
import { decodeFile, decodeRaster } from "../qr/scan";
import { Button, NoticeBanner, SelectField, TextField } from "./ui";

export function ScanScreen() {
  const { t } = useI18n();
  const videoRef = useRef<HTMLVideoElement>(null);
  const streamRef = useRef<MediaStream | null>(null);
  const [text, setText] = useState("");
  const [note, setNote] = useState(t("scan.local"));

  function stop() {
    streamRef.current?.getTracks().forEach((track) => track.stop());
    streamRef.current = null;
  }

  useEffect(() => stop, []);

  async function onFile(file: File | undefined) {
    if (!file) {
      return;
    }
    setNote(t("scan.local"));
    const decoded = await decodeFile(file);
    setText(decoded ?? "");
    setNote(decoded ? t("scan.read") : t("scan.miss"));
  }

  async function start() {
    setNote(t("scan.local"));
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
      await video.play();
      const canvas = document.createElement("canvas");
      const tick = () => {
        if (!streamRef.current || video.readyState < 2) {
          if (streamRef.current) {
            requestAnimationFrame(tick);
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
        void decodeRaster(frame.data, frame.width, frame.height).then(
          (found) => {
            if (!streamRef.current) {
              return;
            }
            if (found) {
              setText(found);
              setNote(t("scan.read"));
            }
            requestAnimationFrame(tick);
          },
        );
      };
      requestAnimationFrame(tick);
    } catch {
      stop();
      setNote(t("scan.denied"));
    }
  }

  return (
    <div className="stack">
      <h1>{t("scan.title")}</h1>
      <p>{t("scan.lead")}</p>
      <NoticeBanner>{t("scan.local")}</NoticeBanner>
      <label className="field">
        <span>{t("scan.file")}</span>
        <input
          type="file"
          accept="image/*"
          onChange={(event) => void onFile(event.target.files?.[0])}
        />
      </label>
      <Button onClick={() => (streamRef.current ? stop() : void start())}>
        {t("scan.camera")}
      </Button>
      <p role="status">{note}</p>
      {text ? <p className="scan-result">{text}</p> : null}
      <video
        ref={videoRef}
        className="camera-view"
        muted
        playsInline
        aria-label={t("scan.camera")}
      >
        <track
          kind="captions"
          srcLang="ru"
          label={t("scan.camera")}
          src="data:text/vtt,WEBVTT"
        />
      </video>
    </div>
  );
}

export function BarcodeScreen() {
  const { t } = useI18n();
  const symbols = barcodeSymbologies();
  const [symbology, setSymbology] = useState(symbols[0] ?? "ean13");
  const [value, setValue] = useState("590123412345");
  const [error, setError] = useState("");
  let drawn: { svg: string; text: string; check: string } | null = null;
  try {
    drawn = encodeBarcode(symbology, value);
  } catch {
    drawn = null;
  }

  function download() {
    if (!drawn) {
      setError(t("barcode.invalid"));
      return;
    }
    const blob = new Blob([drawn.svg], { type: "image/svg+xml" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `${symbology}.svg`;
    link.click();
    URL.revokeObjectURL(url);
  }

  return (
    <div className="stack">
      <h1>{t("barcode.title")}</h1>
      <p>{t("barcode.lead")}</p>
      <SelectField
        id="barcode-kind"
        label={t("barcode.kind")}
        value={symbology}
        onChange={setSymbology}
        options={symbols.map((item) => ({
          value: item,
          label: item.toUpperCase(),
        }))}
      />
      <TextField
        id="barcode-value"
        label={t("barcode.value")}
        value={value}
        onChange={setValue}
      />
      {drawn ? (
        <figure className="barcode-sheet">
          <div dangerouslySetInnerHTML={{ __html: drawn.svg }} />
          <figcaption>
            {drawn.text}. {t("barcode.check")} {drawn.check}
          </figcaption>
        </figure>
      ) : (
        <p role="alert">{t("barcode.invalid")}</p>
      )}
      <Button variant="primary" onClick={download}>
        {t("barcode.download")}
      </Button>
      {error ? <p role="alert">{error}</p> : null}
    </div>
  );
}

const CARD_TEMPLATES = ["line", "sheet"] as const;

export function CardScreen() {
  const { t } = useI18n();
  const [template, setTemplate] =
    useState<(typeof CARD_TEMPLATES)[number]>("line");
  const [name, setName] = useState("");
  const [org, setOrg] = useState("");
  const [title, setTitle] = useState("");
  const [phone, setPhone] = useState("");
  const [email, setEmail] = useState("");
  const [leadName, setLeadName] = useState("");
  const [leadContact, setLeadContact] = useState("");
  const [notice, setNotice] = useState("");
  const leadsOn = provisional.leadsEnabled;

  async function saveContact() {
    setNotice("");
    try {
      const card = await buildPayload("vcard", {
        name,
        org,
        title,
        phone,
        email,
      });
      const blob = new Blob([card], { type: "text/vcard" });
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = "contact.vcf";
      link.click();
      URL.revokeObjectURL(url);
    } catch {
      setNotice(t("card.needName"));
    }
  }

  function submitLead() {
    if (!leadsOn) {
      setNotice(t("card.leadsOff"));
      return;
    }
    setNotice(t("card.leadsOff"));
  }

  return (
    <div className="stack">
      <h1>{t("card.title")}</h1>
      <p>{t("card.lead")}</p>
      <div className="cluster" role="group" aria-label={t("card.templates")}>
        {CARD_TEMPLATES.map((item) => (
          <button
            key={item}
            type="button"
            className="btn"
            aria-pressed={template === item}
            onClick={() => setTemplate(item)}
          >
            {t(item === "line" ? "card.templateLine" : "card.templateSheet")}
          </button>
        ))}
      </div>
      <article className={`contact-card contact-${template}`}>
        <h2>{name || t("card.name")}</h2>
        <p>{title}</p>
        <p>{org}</p>
        <p>{phone}</p>
        <p>{email}</p>
      </article>
      <TextField
        id="card-name"
        label={t("card.name")}
        value={name}
        onChange={setName}
      />
      <TextField
        id="card-org"
        label={t("card.org")}
        value={org}
        onChange={setOrg}
      />
      <TextField
        id="card-title"
        label={t("card.role")}
        value={title}
        onChange={setTitle}
      />
      <TextField
        id="card-phone"
        label={t("card.phone")}
        value={phone}
        onChange={setPhone}
      />
      <TextField
        id="card-email"
        label={t("card.email")}
        value={email}
        onChange={setEmail}
      />
      <Button variant="primary" onClick={() => void saveContact()}>
        {t("card.save")}
      </Button>
      <h2>{t("card.leadForm")}</h2>
      <NoticeBanner>{t("card.leadsOff")}</NoticeBanner>
      <TextField
        id="lead-name"
        label={t("card.visitor")}
        value={leadName}
        onChange={setLeadName}
      />
      <TextField
        id="lead-contact"
        label={t("card.visitorContact")}
        value={leadContact}
        onChange={setLeadContact}
      />
      <Button disabled={!leadsOn} onClick={submitLead}>
        {t("card.sendLead")}
      </Button>
      <p>{t("card.wallet")}</p>
      {notice ? <p role="status">{notice}</p> : null}
    </div>
  );
}

export function ReviewScreen() {
  const { t } = useI18n();
  const [score, setScore] = useState(0);
  const [links, setLinks] = useState(["", "", ""]);
  const [note, setNote] = useState("");
  const [message, setMessage] = useState("");
  const published = provisional.reviewsPublished;
  let route: "positive" | "private" | "" = "";
  let targets: string[] = [];
  if (score) {
    try {
      route = routeReview(score);
      if (route === "positive") {
        targets = reviewTargets(links);
      }
    } catch {
      route = "";
    }
  }

  function publish() {
    setMessage(published ? t("review.routed") : t("review.held"));
  }

  return (
    <div className="stack">
      <h1>{t("review.title")}</h1>
      <p>{t("review.lead")}</p>
      <NoticeBanner>{t("review.held")}</NoticeBanner>
      <div className="cluster" role="group" aria-label={t("review.score")}>
        {[1, 2, 3, 4, 5].map((item) => (
          <button
            key={item}
            type="button"
            className="btn"
            aria-pressed={score === item}
            onClick={() => setScore(item)}
          >
            {item}
          </button>
        ))}
      </div>
      {route === "positive" ? (
        <div className="stack">
          <p>{t("review.positive")}</p>
          {links.map((link, index) => (
            <TextField
              key={index}
              id={`review-link-${index}`}
              label={t("review.link")}
              value={link}
              onChange={(value) =>
                setLinks((current) =>
                  current.map((item, itemIndex) =>
                    itemIndex === index ? value : item,
                  ),
                )
              }
            />
          ))}
          {targets.length ? <p>{targets.join(" ")}</p> : null}
        </div>
      ) : null}
      {route === "private" ? (
        <TextField
          id="review-note"
          label={t("review.private")}
          value={note}
          onChange={setNote}
        />
      ) : null}
      <Button disabled={!published} onClick={publish}>
        {t("review.publish")}
      </Button>
      {message ? <p role="status">{message}</p> : null}
    </div>
  );
}
