import {
  createContext,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { resolveQuality } from "../engines/quality";
import {
  DEFAULT_THEME,
  MOTION_STORAGE_KEY,
  QUALITY_STORAGE_KEY,
  THEME_STORAGE_KEY,
  type MotionName,
  type QualityName,
  type ThemeName,
} from "./tokens";

type ThemeValue = {
  theme: ThemeName;
  setTheme: (theme: ThemeName) => void;
  motion: MotionName;
  setMotion: (motion: MotionName) => void;
  quality: QualityName;
  setQuality: (quality: QualityName) => void;
  reducedBySystem: boolean;
  effectiveMotion: MotionName;
};

const ThemeContext = createContext<ThemeValue | null>(null);

function readTheme(): ThemeName {
  const saved = window.localStorage.getItem(THEME_STORAGE_KEY);
  if (saved === "blueprint" || saved === "paper" || saved === "scan") {
    return saved;
  }
  return DEFAULT_THEME;
}

function readMotion(): MotionName {
  return window.localStorage.getItem(MOTION_STORAGE_KEY) === "reduce"
    ? "reduce"
    : "full";
}

function readQuality(): QualityName {
  const saved = window.localStorage.getItem(QUALITY_STORAGE_KEY);
  const chosen =
    saved === "low" || saved === "medium" || saved === "high" ? saved : null;
  const memory = (navigator as Navigator & { deviceMemory?: number })
    .deviceMemory;
  return resolveQuality({
    saved: chosen,
    narrow: window.matchMedia("(max-width: 600px)").matches,
    cores: navigator.hardwareConcurrency || 8,
    memory: typeof memory === "number" ? memory : null,
  });
}

export function ThemeProvider({ children }: { children: ReactNode }) {
  const [theme, setThemeState] = useState<ThemeName>(readTheme);
  const [motion, setMotionState] = useState<MotionName>(readMotion);
  const [quality, setQualityState] = useState<QualityName>(readQuality);
  const [reducedBySystem, setReducedBySystem] = useState(
    () => window.matchMedia("(prefers-reduced-motion: reduce)").matches,
  );

  useEffect(() => {
    const media = window.matchMedia("(prefers-reduced-motion: reduce)");
    const apply = () => setReducedBySystem(media.matches);
    media.addEventListener("change", apply);
    return () => media.removeEventListener("change", apply);
  }, []);

  const effectiveMotion: MotionName =
    reducedBySystem || motion === "reduce" ? "reduce" : "full";

  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    document.documentElement.dataset.motion = effectiveMotion;
    document.documentElement.dataset.quality = quality;
    window.localStorage.setItem(THEME_STORAGE_KEY, theme);
    window.localStorage.setItem(MOTION_STORAGE_KEY, motion);
    window.localStorage.setItem(QUALITY_STORAGE_KEY, quality);
  }, [theme, motion, quality, effectiveMotion]);

  const value = useMemo(
    () => ({
      theme,
      setTheme: setThemeState,
      motion,
      setMotion: setMotionState,
      quality,
      setQuality: setQualityState,
      reducedBySystem,
      effectiveMotion,
    }),
    [theme, motion, quality, reducedBySystem, effectiveMotion],
  );

  return (
    <ThemeContext.Provider value={value}>{children}</ThemeContext.Provider>
  );
}

export function useTheme(): ThemeValue {
  const value = useContext(ThemeContext);
  if (!value) {
    throw new Error("ThemeProvider is missing");
  }
  return value;
}
