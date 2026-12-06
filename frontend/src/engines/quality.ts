import type { QualityName } from "../design/tokens";
import { provisional } from "../qr/provisional";

export function resolveQuality(input: {
  saved: QualityName | null;
  narrow: boolean;
  cores: number;
  memory: number | null;
}): QualityName {
  if (input.saved) {
    return input.saved;
  }
  if (
    input.narrow ||
    input.cores <= 4 ||
    (input.memory !== null && input.memory <= 4)
  ) {
    return "low";
  }
  return "medium";
}

/** Provisional frame spacing. A cap of 0 means the loop is not paced. */
export function frameDue(now: number, last: number, cap: number): boolean {
  if (cap <= 0) {
    return true;
  }
  return now - last >= 1000 / cap;
}

export function scenePaused(hidden: boolean, onScreen: boolean): boolean {
  return hidden || !onScreen;
}

export type SimulatorInput = {
  angle: number;
  light: number;
  shadow: number;
  distance: number;
};

function clamp(value: number, min: number, max: number): number {
  if (Number.isNaN(value)) {
    return min;
  }
  return Math.min(max, Math.max(min, value));
}

export function clampSimulator(input: SimulatorInput): SimulatorInput {
  return {
    angle: clamp(input.angle, 0, provisional.studioAngleMax),
    light: clamp(input.light, 0, 1),
    shadow: clamp(input.shadow, 0, 1),
    distance: clamp(
      input.distance + provisional.studioDeviceOffset,
      provisional.studioDistanceMin,
      provisional.studioDistanceMax,
    ),
  };
}
