import type { Card, Clip } from "./api";

export const FRAME_EPS = 1e-6;

/** Where a clip may start and end without cutting a word (`/api/stops`), source seconds. */
export interface Stops { in: number[]; out: number[]; words: [number, number][] }

export const endOf = (c: Clip) => c.at + c.duration;

interface Cut { fps: number; clips: Clip[]; cards: Card[] }
const shape = (v: Cut) => JSON.stringify([v.fps, v.clips.map((c) => [c.id, c.track, c.media, c.at, c.in, c.out, c.speed]), v.cards.map((c) => [c.id, c.at, c.duration])]);

/** Is everything still where it was? Captions, levels and refitted music also bring a new view. */
export const sameCut = (a: Cut, b: Cut) => shape(a) === shape(b);

export function nearest(points: number[], t: number): number | undefined {
  let best: number | undefined;
  for (const p of points) if (best === undefined || Math.abs(p - t) < Math.abs(best - t)) best = p;
  return best;
}

/** An edge being dragged to source second `t`: held at a gap between words when close to one, and never inside a word. */
export function snapEdge(stops: Stops | null, edge: "in" | "out", t: number, reach: number): { t: number; held: boolean } {
  const p = stops && nearest(stops[edge], t);
  if (p === null || p === undefined) return { t, held: false };
  const inWord = stops!.words.some(([a, b]) => a + 0.03 < t && t < b - 0.03);
  return inWord || Math.abs(p - t) <= reach ? { t: p, held: true } : { t, held: false };
}

/** The new in / out of a clip whose edge is dragged by `by` seconds of video, in whole frames, inside its source. */
export function dragEdge(c: Clip, edge: "in" | "out", by: number, fps: number, stops: Stops | null, reach: number) {
  const top = c.media_duration ?? Infinity, frame = c.speed / fps, least = 0.2 * c.speed;
  const [lo, hi] = edge === "in" ? [0, c.out - least] : [c.in + least, Math.max(top, c.out)];
  const snapped = snapEdge(stops, edge, c[edge] + by * c.speed, reach * c.speed);
  let k = Math.round((Math.min(hi, Math.max(lo, snapped.t)) - c[edge]) / frame);
  while (k && c[edge] + k * frame < lo - FRAME_EPS) k++;
  while (k && c[edge] + k * frame > hi + FRAME_EPS) k--;
  const t = c[edge] + k * frame;
  return { t, by: (k * frame) / c.speed, held: snapped.held, end: edge === "in" ? t <= frame : t >= top - frame };
}

/** The main clip a dragged one would follow when let go at second `t` ("" = first), and where that is. */
export function dropAfter(main: Clip[], id: string, t: number): { after: string; at: number } {
  let best = { after: "", at: 0 }, prev = "";
  for (const c of main) {
    if (Math.abs(endOf(c) - t) < Math.abs(best.at - t)) best = { after: c.id === id ? prev : c.id, at: endOf(c) };
    if (c.id !== id) prev = c.id;
  }
  return best;
}

/** Where the playhead goes when the cut changes: it stays on the moment it was on. Output frames. */
export function sameMoment(was: Clip[], now: Clip[], frame: number, fps: number): number {
  const main = (cs: Clip[]) => cs.filter((c) => c.track === "main");
  const old = main(was), t = (frame + 1e-3) / fps, i = old.findIndex((c) => t >= c.at && t < endOf(c));
  if (i < 0) return frame;
  const c = old[i], src = c.in + (t - c.at) * c.speed, there = main(now);
  const inside = (x: Clip) => x.media === c.media && src >= x.in - FRAME_EPS && src < x.out;
  const same = there.find((x) => x.id === c.id);
  const x = same && inside(same) ? same : there.find((y) => inside(y) && !old.some((o) => o.id === y.id)) ?? same;
  if (!x) {                                                // gone: what comes next
    const next = old.slice(i + 1).map((o) => there.find((y) => y.id === o.id)).find(Boolean);
    return next ? Math.round(next.at * fps) : frame;
  }
  if (x === c || (x.at === c.at && x.in === c.in && x.speed === c.speed && inside(x))) return frame;
  const last = Math.ceil(endOf(x) * fps - 1e-3) - 1, first = Math.round(x.at * fps);
  return Math.max(first, Math.min(last, Math.round((x.at + (src - x.in) / x.speed) * fps - 1e-3)));
}
