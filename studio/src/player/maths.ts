import type { Span } from "../api";

export const SR = 48000;
export const db = (x: number) => 10 ** (x / 20);

/** Index of the span showing on output frame `f` (spans are in order and leave no holes). */
export function spanAt(spans: Span[], f: number): number {
  let lo = 0, hi = spans.length - 1;
  while (lo < hi) {
    const mid = (lo + hi + 1) >> 1;
    if (spans[mid].f0 <= f) lo = mid; else hi = mid - 1;
  }
  return lo;
}

/** Source seconds wanted on frame `k` of a span whose first picture is at `first`. The render picks
 *  the picture nearest to the output frame, so aim half an output frame past it. */
export const wanted = (first: number, k: number, speed: number, fps: number) => first + ((k + 0.5) * speed) / fps - 1e-6;

/** The first picture ffmpeg keeps when it starts at `srcIn`: the first one not before it. */
export const firstPicture = (srcIn: number, ts: number, duration: number) => (ts < srcIn - 2e-5 ? ts + duration : ts);

/** Value of a line through corner points [x, y] at x. */
export function onLine(pts: [number, number][], x: number): number {
  if (!pts.length || x <= pts[0][0]) return pts[0]?.[1] ?? 0;
  let lo = 0, hi = pts.length - 1;
  if (x >= pts[hi][0]) return pts[hi][1];
  while (hi - lo > 1) {
    const mid = (lo + hi) >> 1;
    if (pts[mid][0] <= x) lo = mid; else hi = mid;
  }
  const [a, ya] = pts[lo], [b, yb] = pts[hi];
  return ya + ((yb - ya) * (x - a)) / (b - a || 1);
}

export interface Piece { key: string; sound: string; from: number; n: number; at: number }

/** Cut a sound window into pieces of whole samples that join without a seam. `at`, `from`, `n` in samples. */
export function pieces(w: { sound: string; at: number; offset: number; length: number }, size: number): Piece[] {
  const at = Math.round(w.at * SR), from = Math.round(w.offset * SR), n = Math.round(w.length * SR);
  const out: Piece[] = [];
  for (let i = 0; i < n; i += size) {
    out.push({ key: `${w.sound}@${at + i}:${from + i}`, sound: w.sound, from: from + i, n: Math.min(size, n - i), at: at + i });
  }
  return out;
}
