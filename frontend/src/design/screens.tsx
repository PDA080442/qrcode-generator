import { useEffect, useId, useRef, useState } from "react";
import { loadPixiEngine, loadThreeEngine } from "../engines/load";
import { useI18n } from "../i18n/I18nProvider";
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

type View = "flat" | "pen" | "wire";

function Stage({
  caption,
  missing,
  flatLabel,
  penLabel,
  wireLabel,
  oneEngine,
}: {
  caption: string;
  missing: string;
  flatLabel: string;
  penLabel: string;
  wireLabel: string;
  oneEngine: string;
}) {
  const { quality, effectiveMotion } = useTheme();
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const [view, setView] = useState<View>("flat");
  const [note, setNote] = useState("");
  const captionId = useId();

  useEffect(() => {
    if (view === "flat") {
      return;
    }
    const canvas = canvasRef.current;
    if (!canvas) {
      return;
    }
    let stopped = false;
    let handle: { stop: () => void } | null = null;
    const loader = view === "wire" ? loadThreeEngine() : loadPixiEngine();
    void loader
      .then((engine) => {
        if (stopped) {
          return null;
        }
        return engine.mountBlueprintSpike(canvas, {
          animate: effectiveMotion === "full",
          quality,
        });
      })
      .then((next) => {
        if (!next || stopped) {
          next?.stop();
          return;
        }
        handle = next;
      })
      .catch(() => {
        if (!stopped) {
          setNote(missing);
          setView("flat");
        }
      });
    return () => {
      stopped = true;
      handle?.stop();
    };
  }, [view, effectiveMotion, quality, missing]);

  const showSheet = view === "flat" || note.length > 0;
  return (
    <figure className="stage" aria-labelledby={captionId}>
      <figcaption id={captionId}>{caption}</figcaption>
      <div className="cluster" role="group" aria-label={oneEngine}>
        <Button onClick={() => setView("flat")}>{flatLabel}</Button>
        <Button onClick={() => setView("pen")}>{penLabel}</Button>
        <Button onClick={() => setView("wire")}>{wireLabel}</Button>
      </div>
      <p className="hint">{oneEngine}</p>
      {note ? <p>{note}</p> : null}
      {showSheet ? (
        <div className="stage-sheet" />
      ) : (
        <canvas ref={canvasRef} className="stage-canvas" aria-hidden="true" />
      )}
    </figure>
  );
}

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

export function EditorScreen() {
  const { t } = useI18n();
  const [name, setName] = useState("");
  const [phone, setPhone] = useState("");
  const [simple, setSimple] = useState(true);
  const [dynamic, setDynamic] = useState(false);
  const [toast, setToast] = useState<string | null>(null);
  const [open, setOpen] = useState(false);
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
        <TextField
          id="sheet-name"
          label={t("field.name")}
          value={name}
          onChange={setName}
        />
        <TextField
          id="sheet-phone"
          label={t("field.phone")}
          value={phone}
          inputMode="tel"
          hint={t("field.hintPhone")}
          error={
            phone && !phoneComplete(phone) ? t("field.incomplete") : undefined
          }
          onChange={(value) => setPhone(maskPhone(value))}
        />
        <p className="stamp">
          {t("editor.versionLabel")}: {t("editor.versionEmpty")}
        </p>
        <p className="stamp">
          {t("editor.sizeLabel")}: {t("editor.sizeEmpty")}
        </p>
        <Button
          variant="primary"
          block
          onClick={() => setToast(t("toast.message"))}
        >
          {t("editor.download")}
        </Button>
        <ToastRegion
          message={toast}
          dismissLabel={t("toast.dismiss")}
          onDismiss={() => setToast(null)}
        />
      </div>
      <div className={simple ? "stack" : "editor-grid"}>
        <Stage
          caption={t("editor.stageCaption")}
          missing={t("editor.webglMissing")}
          flatLabel={t("editor.showFlat")}
          penLabel={t("editor.showPen")}
          wireLabel={t("editor.showWire")}
          oneEngine={t("editor.oneEngine")}
        />
        <div className="stack">
          <SwitchField
            label={t("switch.simple")}
            hint={t("switch.simpleHint")}
            checked={simple}
            onChange={setSimple}
          />
          {simple ? (
            <Button onClick={() => setSimple(false)}>
              {t("editor.showSpec")}
            </Button>
          ) : (
            <Card
              title={t("editor.spec")}
              stamp={name || t("editor.versionEmpty")}
            >
              <Button onClick={() => setOpen(true)}>{t("modal.open")}</Button>
            </Card>
          )}
        </div>
      </div>
      <Modal
        title={t("modal.title")}
        open={open}
        closeLabel={t("modal.close")}
        onClose={() => setOpen(false)}
      >
        <p>{t("modal.body")}</p>
      </Modal>
    </div>
  );
}

export function LabScreen() {
  const { t } = useI18n();
  return (
    <div className="stack">
      <h1>{t("lab.title")}</h1>
      <p>{t("lab.note")}</p>
      <Warning title={t("warn.scanTitle")}>{t("warn.scanBody")}</Warning>
      <HelpTip
        label={t("help.open")}
        title={t("help.scanTitle")}
        href="/help/#scan"
      >
        {t("help.scanBody")}
      </HelpTip>
      <DataTable
        caption={t("table.caption")}
        columns={[t("lab.check"), t("lab.result"), t("lab.limit")]}
        rows={[
          [t("lab.quiet"), t("lab.unset"), t("lab.unset")],
          [t("lab.contrast"), t("lab.unset"), t("lab.unset")],
        ]}
        empty={t("table.empty")}
      />
    </div>
  );
}

export function AccountScreen() {
  const { t } = useI18n();
  const [sample, setSample] = useState(false);
  return (
    <div className="stack">
      <h1>{t("account.title")}</h1>
      <PrivacyMark label={t("privacy.mark")} />
      {sample ? (
        <>
          <p className="hint">{t("table.sampleNote")}</p>
          <DataTable
            caption={t("account.title")}
            columns={[t("field.name"), t("table.version"), t("table.status")]}
            rows={[
              [t("table.rowName"), t("table.rowVersion"), t("table.rowStatus")],
            ]}
            empty={t("account.empty")}
          />
        </>
      ) : (
        <StatusBlock kind="empty" title={t("account.empty")} />
      )}
      <Button onClick={() => setSample((value) => !value)}>
        {t("table.sampleNote")}
      </Button>
    </div>
  );
}

export function BuilderScreen() {
  const { t } = useI18n();
  return (
    <div className="stack">
      <h1>{t("builder.title")}</h1>
      <p>{t("builder.lead")}</p>
      <ol className="builder-list">
        <li>
          <Card title={t("builder.hero")}>{t("landing.simple")}</Card>
        </li>
        <li>
          <Card title={t("builder.text")}>{t("landing.lead")}</Card>
        </li>
        <li>
          <Card title={t("builder.slot")}>{t("editor.stageCaption")}</Card>
        </li>
      </ol>
    </div>
  );
}

export function AnalyticsScreen() {
  const { t } = useI18n();
  return (
    <div className="stack">
      <h1>{t("analytics.title")}</h1>
      <div
        className="chart-frame"
        role="img"
        aria-label={t("analytics.empty")}
      />
      <StatusBlock kind="empty" title={t("analytics.empty")} />
    </div>
  );
}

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
  | "gallery";

export function screenFromPath(path: string): ScreenId {
  if (path.endsWith("/editor")) return "editor";
  if (path.endsWith("/lab")) return "lab";
  if (path.endsWith("/account")) return "account";
  if (path.endsWith("/builder")) return "builder";
  if (path.endsWith("/analytics")) return "analytics";
  if (path.endsWith("/help")) return "help";
  if (path.endsWith("/gallery")) return "gallery";
  return "landing";
}
