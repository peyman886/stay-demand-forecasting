"use client";

import { useSyncExternalStore } from "react";

/** Phone-width layouts (charts with long category labels, maps of a wide country). */
const NARROW = "(max-width: 640px)";

function subscribe(onChange: () => void) {
  const media = window.matchMedia(NARROW);
  media.addEventListener("change", onChange);
  return () => media.removeEventListener("change", onChange);
}

export function useNarrow(): boolean {
  return useSyncExternalStore(subscribe, () => window.matchMedia(NARROW).matches, () => false);
}
