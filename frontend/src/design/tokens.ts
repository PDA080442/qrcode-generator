export type ThemeName = "blueprint" | "paper" | "scan";
export type QualityName = "low" | "medium" | "high";
export type MotionName = "full" | "reduce";

/** Provisional until the owner chooses the default theme (DESIGN.md section 3). */
export const DEFAULT_THEME: ThemeName = "blueprint";

export const THEME_STORAGE_KEY = "qr_theme";
export const MOTION_STORAGE_KEY = "qr_motion";
export const QUALITY_STORAGE_KEY = "qr_quality";

export type ContrastPair = {
  name: string;
  foreground: string;
  background: string;
  minimum: number;
};

/** Pairs from DESIGN.md, plus the paper and scan themes built from the same inks. */
export const CONTRAST_PAIRS: ContrastPair[] = [
  {
    name: "blueprint text",
    foreground: "#F5F9FF",
    background: "#0E3B66",
    minimum: 4.5,
  },
  {
    name: "blueprint muted",
    foreground: "#8DB3D6",
    background: "#0E3B66",
    minimum: 4.5,
  },
  {
    name: "blueprint line",
    foreground: "#BFE0FF",
    background: "#0E3B66",
    minimum: 4.5,
  },
  {
    name: "blueprint marker",
    foreground: "#FFD23F",
    background: "#0E3B66",
    minimum: 3,
  },
  {
    name: "blueprint ok",
    foreground: "#6DE3A0",
    background: "#0E3B66",
    minimum: 4.5,
  },
  {
    name: "blueprint danger large",
    foreground: "#FF6B5B",
    background: "#0E3B66",
    minimum: 3,
  },
  { name: "flat qr", foreground: "#0E3B66", background: "#F5F9FF", minimum: 7 },
  {
    name: "paper text",
    foreground: "#0E3B66",
    background: "#F5F9FF",
    minimum: 4.5,
  },
  {
    name: "paper muted",
    foreground: "#1E5A94",
    background: "#F5F9FF",
    minimum: 4.5,
  },
  {
    name: "paper danger",
    foreground: "#9E2B22",
    background: "#F5F9FF",
    minimum: 4.5,
  },
  {
    name: "paper ok",
    foreground: "#0E6B45",
    background: "#F5F9FF",
    minimum: 4.5,
  },
  {
    name: "paper focus",
    foreground: "#6B5200",
    background: "#F5F9FF",
    minimum: 4.5,
  },
  {
    name: "scan text",
    foreground: "#000000",
    background: "#FFFFFF",
    minimum: 7,
  },
];

/**
 * Renderer knobs. OD-18 still has no approved frame budget.
 * A provisional cap lives in shared/qr-provisional.json as studioFpsCap.
 * It is a guard for the spatial view, not a published performance claim.
 * pixelRatio is a provisional canvas setting.
 */
export const QUALITY_SETTINGS: Record<
  QualityName,
  { pixelRatio: number; antialias: boolean }
> = {
  low: { pixelRatio: 1, antialias: false },
  medium: { pixelRatio: 1.5, antialias: true },
  high: { pixelRatio: 2, antialias: true },
};
