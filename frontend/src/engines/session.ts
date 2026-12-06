import { acquireContext } from "./budget";
import { frameDue, scenePaused } from "./quality";
import { provisional } from "../qr/provisional";

export type EnginePatch = {
  yaw?: number;
  pitch?: number;
  light?: number;
  angle?: number;
  shadow?: number;
  distance?: number;
};

export type CameraShot = {
  camera: string | null;
};

export type EngineHandle = {
  stop: () => void;
  update: (patch: EnginePatch) => void;
  capture?: () => Promise<CameraShot>;
};

let active: EngineHandle | null = null;

function claim(session: EngineHandle): void {
  if (active && active !== session) {
    active.stop();
  }
  active = session;
}

function releaseClaim(session: EngineHandle): void {
  if (active === session) {
    active = null;
  }
}

function guard(handle: EngineHandle, release: () => void): EngineHandle {
  const original = handle.stop.bind(handle);
  let done = false;
  handle.stop = () => {
    if (done) {
      return;
    }
    done = true;
    original();
    releaseClaim(handle);
    release();
  };
  claim(handle);
  return handle;
}

/** One spatial renderer at a time. stop() is safe to call twice. */
export function openTracked(factory: () => EngineHandle): EngineHandle {
  const release = acquireContext();
  try {
    return guard(factory(), release);
  } catch (error) {
    release();
    throw error;
  }
}

export async function openTrackedAsync(
  factory: () => Promise<EngineHandle>,
): Promise<EngineHandle> {
  const release = acquireContext();
  try {
    return guard(await factory(), release);
  } catch (error) {
    release();
    throw error;
  }
}

export function runLoop(options: {
  animate: boolean;
  target: Element;
  draw: () => void;
}): { stop: () => void } {
  const cap = provisional.studioFpsCap;
  let disposed = false;
  let frame = 0;
  let last = 0;
  let hidden = document.hidden;
  let onScreen = true;
  const wake = () => {
    if (!scenePaused(hidden, onScreen)) {
      schedule();
    }
  };
  const onVis = () => {
    hidden = document.hidden;
    wake();
  };
  document.addEventListener("visibilitychange", onVis);
  let observer: IntersectionObserver | null = null;
  if (typeof IntersectionObserver !== "undefined") {
    observer = new IntersectionObserver((entries) => {
      onScreen = entries.some((entry) => entry.isIntersecting);
      wake();
    });
    observer.observe(options.target);
  }
  const tick = (now: number) => {
    frame = 0;
    if (disposed || scenePaused(hidden, onScreen)) {
      return;
    }
    if (frameDue(now, last, cap)) {
      last = now;
      options.draw();
    }
    schedule();
  };
  const schedule = () => {
    if (disposed || frame || !options.animate) {
      return;
    }
    frame = window.requestAnimationFrame(tick);
  };
  options.draw();
  if (options.animate && !scenePaused(hidden, onScreen)) {
    schedule();
  }
  return {
    stop() {
      disposed = true;
      if (frame) {
        window.cancelAnimationFrame(frame);
      }
      document.removeEventListener("visibilitychange", onVis);
      observer?.disconnect();
    },
  };
}
