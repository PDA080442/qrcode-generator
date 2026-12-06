import { useEffect, useMemo, useRef, useState } from "react";
import {
  modulesEqual,
  neutralRaster,
  snapshotModules,
  visualFrames,
} from "../engines/contract";
import {
  loadMockups,
  loadPixiLayer,
  loadSimulator,
  loadStudio,
} from "../engines/load";
import type { EngineHandle } from "../engines/session";
import { webglAvailable } from "../engines/webgl";
import { useI18n } from "../i18n/I18nProvider";
import { describeAnatomy, paintAnatomy } from "../qr/anatomy";
import type { QrMatrix } from "../qr/matrix";
import { provisional } from "../qr/provisional";
import { useTheme } from "./theme";
import { SelectField, SwitchField } from "./ui";

const WEBGL_MODES = new Set([
  "studio",
  "card",
  "mug",
  "pack",
  "poster",
  "simulate",
  "pixi",
]);

type Mode =
  | "flat"
  | "studio"
  | "card"
  | "mug"
  | "pack"
  | "poster"
  | "simulate"
  | "pixi"
  | "anatomy";

const BAND = {
  spare: "editor.anatomySpare",
  tight: "editor.anatomyTight",
  over: "editor.anatomyOver",
} as const;

function RangeField({
  label,
  min,
  max,
  step,
  value,
  onChange,
}: {
  label: string;
  min: number;
  max: number;
  step: number;
  value: number;
  onChange: (value: number) => void;
}) {
  return (
    <label className="field">
      <span>{label}</span>
      <input
        type="range"
        min={min}
        max={max}
        step={step}
        value={value}
        onChange={(event) => onChange(Number(event.target.value))}
      />
    </label>
  );
}

export function StudioPanel({
  matrix,
  logoScale,
}: {
  matrix: QrMatrix | null;
  logoScale: number;
}) {
  const { t } = useI18n();
  const { quality, setQuality, effectiveMotion } = useTheme();
  const [mode, setMode] = useState<Mode>("flat");
  const [blocked, setBlocked] = useState(false);
  const [economy, setEconomy] = useState(false);
  const [material, setMaterial] = useState("paper");
  const [yaw, setYaw] = useState(28);
  const [pitch, setPitch] = useState(18);
  const [light, setLight] = useState(1);
  const [angle, setAngle] = useState(0);
  const [shadow, setShadow] = useState(0);
  const [distance, setDistance] = useState(1);
  const [neutral, setNeutral] = useState<string | null>(null);
  const [cameraText, setCameraText] = useState<string | null>(null);
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const anatomyRef = useRef<HTMLCanvasElement>(null);
  const handleRef = useRef<EngineHandle | null>(null);
  const patchRef = useRef({ yaw, pitch, light, angle, shadow, distance });

  const matrixSame = useMemo(() => {
    if (!matrix) {
      return true;
    }
    const before = snapshotModules(matrix.modules);
    visualFrames(matrix, 6);
    return modulesEqual(before, matrix.modules);
  }, [matrix]);

  const anatomy = useMemo(() => {
    if (!matrix || mode !== "anatomy") {
      return null;
    }
    try {
      return describeAnatomy(matrix, logoScale);
    } catch {
      return null;
    }
  }, [matrix, mode, logoScale]);

  function choose(next: string) {
    const modeNext = next as Mode;
    setBlocked(WEBGL_MODES.has(modeNext) && !webglAvailable());
    setMode(modeNext);
    setNeutral(null);
    setCameraText(null);
  }

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas || !matrix || blocked || !WEBGL_MODES.has(mode)) {
      return;
    }
    let alive = true;
    const animate = effectiveMotion === "full" && !economy;
    const ready = (handle: EngineHandle) => {
      if (!alive) {
        handle.stop();
        return;
      }
      handleRef.current = handle;
      const patch = patchRef.current;
      handle.update({
        yaw: (patch.yaw * Math.PI) / 180,
        pitch: (patch.pitch * Math.PI) / 180,
        light: patch.light,
        angle: patch.angle,
        shadow: patch.shadow,
        distance: patch.distance,
      });
      if (mode === "simulate" && handle.capture) {
        void handle.capture().then((shot) => {
          if (alive) {
            setCameraText(shot.camera);
          }
        });
      }
    };
    const fail = () => {
      if (alive) {
        setBlocked(true);
      }
    };
    if (mode === "studio") {
      void loadStudio().then((mod) => {
        try {
          ready(
            mod.mountStudio(canvas, {
              matrix,
              quality,
              animate,
              material: material === "modules" ? "modules" : "paper",
            }),
          );
        } catch {
          fail();
        }
      }, fail);
    } else if (mode === "simulate") {
      void loadSimulator().then((mod) => {
        try {
          ready(mod.mountSimulator(canvas, { matrix, quality, animate }));
        } catch {
          fail();
        }
      }, fail);
    } else if (mode === "pixi") {
      void loadPixiLayer().then((mod) => {
        void mod
          .mountPixiLayer(canvas, { matrix, quality, animate })
          .then(ready, fail);
      }, fail);
    } else if (
      mode === "card" ||
      mode === "mug" ||
      mode === "pack" ||
      mode === "poster"
    ) {
      const kind = mode;
      void loadMockups().then((mod) => {
        try {
          ready(mod.mountMockup(canvas, { matrix, quality, animate, kind }));
        } catch {
          fail();
        }
      }, fail);
    }
    return () => {
      alive = false;
      handleRef.current?.stop();
      handleRef.current = null;
    };
  }, [mode, matrix, blocked, quality, economy, effectiveMotion, material]);

  useEffect(() => {
    patchRef.current = { yaw, pitch, light, angle, shadow, distance };
    const handle = handleRef.current;
    if (!handle) {
      return;
    }
    handle.update({
      yaw: (yaw * Math.PI) / 180,
      pitch: (pitch * Math.PI) / 180,
      light,
      angle,
      shadow,
      distance,
    });
    if (mode !== "simulate" || !handle.capture) {
      return;
    }
    let alive = true;
    void handle.capture().then((shot) => {
      if (alive) {
        setCameraText(shot.camera);
      }
    });
    return () => {
      alive = false;
    };
  }, [yaw, pitch, light, angle, shadow, distance, mode]);

  useEffect(() => {
    if (mode !== "simulate" || !matrix) {
      return;
    }
    let alive = true;
    const raster = neutralRaster(matrix, 8);
    void import("jsqr").then((mod) => {
      if (!alive) {
        return;
      }
      const code = mod.default(raster.data, raster.width, raster.height);
      setNeutral(code?.data ?? "");
    });
    return () => {
      alive = false;
    };
  }, [mode, matrix]);

  useEffect(() => {
    if (!anatomy) {
      return;
    }
    const canvas = anatomyRef.current;
    if (!canvas) {
      return;
    }
    paintAnatomy(canvas, anatomy);
  }, [anatomy]);

  const spatial = WEBGL_MODES.has(mode);

  return (
    <section className="studio-panel stack">
      <h2>{t("editor.studioTitle")}</h2>
      <p>{t("editor.studioLead")}</p>
      <p role="status">
        {matrixSame
          ? t("editor.studioMatrixSame")
          : t("editor.studioMatrixDrift")}
      </p>
      <SelectField
        id="studio-mode"
        label={t("editor.studioMode")}
        value={mode}
        onChange={choose}
        options={[
          { value: "flat", label: t("editor.showFlat") },
          { value: "studio", label: t("editor.modeStudio") },
          { value: "card", label: t("editor.modeCard") },
          { value: "mug", label: t("editor.modeMug") },
          { value: "pack", label: t("editor.modePack") },
          { value: "poster", label: t("editor.modePoster") },
          { value: "simulate", label: t("editor.modeSimulate") },
          { value: "pixi", label: t("editor.modePixi") },
          { value: "anatomy", label: t("editor.modeAnatomy") },
        ]}
      />
      <SelectField
        id="studio-quality"
        label={t("editor.studioQuality")}
        value={quality}
        onChange={(value) => {
          if (value === "low" || value === "medium" || value === "high") {
            setQuality(value);
          }
        }}
        options={[
          { value: "low", label: t("editor.qualityLow") },
          { value: "medium", label: t("editor.qualityMedium") },
          { value: "high", label: t("editor.qualityHigh") },
        ]}
      />
      <SwitchField
        label={t("editor.studioEconomy")}
        hint={t("editor.studioEconomyHint")}
        checked={economy || effectiveMotion === "reduce"}
        onChange={setEconomy}
      />
      <p>{t("editor.studioPause")}</p>
      {spatial && !blocked ? <p>{t("editor.oneEngine")}</p> : null}
      {blocked ? <p role="status">{t("editor.webglMissing")}</p> : null}
      {spatial && !blocked ? (
        <canvas
          ref={canvasRef}
          className="studio-canvas"
          role="img"
          aria-label={t("editor.studioCanvas")}
        />
      ) : null}
      {mode === "studio" && !blocked ? (
        <div className="stack">
          <SelectField
            id="studio-material"
            label={t("editor.studioMaterial")}
            value={material}
            onChange={setMaterial}
            options={[
              { value: "paper", label: t("editor.materialPaper") },
              { value: "modules", label: t("editor.materialModules") },
            ]}
          />
          <RangeField
            label={t("editor.studioYaw")}
            min={0}
            max={360}
            step={1}
            value={yaw}
            onChange={setYaw}
          />
          <RangeField
            label={t("editor.studioPitch")}
            min={0}
            max={70}
            step={1}
            value={pitch}
            onChange={setPitch}
          />
          <RangeField
            label={t("editor.studioLight")}
            min={0}
            max={1}
            step={0.05}
            value={light}
            onChange={setLight}
          />
        </div>
      ) : null}
      {mode === "card" ||
      mode === "mug" ||
      mode === "pack" ||
      mode === "poster" ? (
        <RangeField
          label={t("editor.studioYaw")}
          min={0}
          max={360}
          step={1}
          value={yaw}
          onChange={setYaw}
        />
      ) : null}
      {mode === "simulate" ? (
        <div className="stack">
          <p>{t("editor.simRange")}</p>
          <RangeField
            label={t("editor.simAngle")}
            min={0}
            max={provisional.studioAngleMax}
            step={1}
            value={angle}
            onChange={setAngle}
          />
          <RangeField
            label={t("editor.studioLight")}
            min={0}
            max={1}
            step={0.05}
            value={light}
            onChange={setLight}
          />
          <RangeField
            label={t("editor.simShadow")}
            min={0}
            max={1}
            step={0.05}
            value={shadow}
            onChange={setShadow}
          />
          <RangeField
            label={t("editor.simDistance")}
            min={provisional.studioDistanceMin}
            max={provisional.studioDistanceMax}
            step={0.05}
            value={distance}
            onChange={setDistance}
          />
          <p>{t("editor.simNeutral")}</p>
          {neutral === null ? null : (
            <p role="status">
              {neutral ? (
                <>
                  {t("editor.simDecoded")} {neutral}
                </>
              ) : (
                t("editor.simMiss")
              )}
            </p>
          )}
          <p>{t("editor.simCamera")}</p>
          {cameraText === null ? null : (
            <p role="status">
              {cameraText ? (
                <>
                  {t("editor.simDecoded")} {cameraText}
                </>
              ) : (
                t("editor.simMiss")
              )}
            </p>
          )}
        </div>
      ) : null}
      {mode === "anatomy" ? (
        <div className="stack">
          {anatomy ? (
            <>
              <ul className="reason-list">
                <li>
                  {t("editor.anatomyFinder")} {anatomy.counts.finder}
                </li>
                <li>
                  {t("editor.anatomyTiming")} {anatomy.counts.timing}
                </li>
                <li>
                  {t("editor.anatomyAlignment")} {anatomy.counts.alignment}
                </li>
                <li>
                  {t("editor.anatomyFormat")} {anatomy.counts.format}
                </li>
                <li>
                  {t("editor.anatomyVersion")} {anatomy.counts.version}
                </li>
                <li>
                  {t("editor.anatomyData")} {anatomy.counts.data}
                </li>
                <li>
                  {t("editor.anatomyEcc")} {anatomy.counts.ecc}
                </li>
                <li>
                  {t("editor.anatomyRemainder")} {anatomy.counts.remainder}
                </li>
                <li>
                  {t("editor.anatomyCovered")} {anatomy.coveredCodewords}
                </li>
              </ul>
              <p>{t(BAND[anatomy.band])}</p>
              <canvas
                ref={anatomyRef}
                className="anatomy-map"
                role="img"
                aria-label={t("editor.anatomyMap")}
              />
            </>
          ) : (
            <p>{t("editor.anatomyEmpty")}</p>
          )}
        </div>
      ) : null}
    </section>
  );
}
