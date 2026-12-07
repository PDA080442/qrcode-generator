let live = 0;

export function liveContexts(): number {
  return live;
}

export function acquireContext(): () => void {
  live += 1;
  let released = false;
  return () => {
    if (released) {
      return;
    }
    released = true;
    live -= 1;
  };
}
