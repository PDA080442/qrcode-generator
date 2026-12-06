import { contrastRatio } from "../design/contrast";
import type { DrawStyle } from "./render";
import { provisional } from "./provisional";

export function reviewStyle(style: DrawStyle): string[] {
  const warnings: string[] = [];
  if (
    contrastRatio(style.foreground, style.background) < provisional.contrastWarn
  ) {
    warnings.push("contrast");
  }
  if (
    style.gradientTo &&
    contrastRatio(style.gradientTo, style.background) < provisional.contrastWarn
  ) {
    warnings.push("gradient");
  }
  if (
    style.logoScale > 0 &&
    style.logoScale * style.logoScale > provisional.logoWarnRatio
  ) {
    warnings.push("logo");
  }
  return warnings;
}
