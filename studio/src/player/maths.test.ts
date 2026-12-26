import { expect, test } from "vitest";
import { SR, firstPicture, onLine, pieces, spanAt, wanted } from "./maths";

const FPS = 30000 / 1001;
const span = (f0: number, frames: number) => ({ f0, frames, clip: "c", media: "m", src_in: 0, speed: 1 });

test("spanAt finds the span of any frame, edges included", () => {
  const spans = [span(0, 10), span(10, 1), span(11, 50)];
  expect([0, 9, 10, 11, 60].map((f) => spanAt(spans, f))).toEqual([0, 0, 1, 2, 2]);
});

test("frame k shows source picture first + k at the same rate, never its neighbour", () => {
  const pts = Array.from({ length: 400 }, (_, i) => i / 29.97);         // a proxy's own, slightly different, clock
  const at = (t: number) => pts.findLastIndex((p) => p <= t);
  for (const j of [0, 57, 199]) {
    const first = firstPicture(pts[j] - 0.01, pts[Math.max(0, j - 1)], j ? 1 / 29.97 : 0);
    for (let k = 0; k < 200; k++) expect(at(wanted(first, k, 1, FPS))).toBe(j + k);
  }
});

test("a start between two pictures takes the later one, as ffmpeg does", () => {
  expect(firstPicture(1.02, 1.0, 1 / 30)).toBeCloseTo(1 + 1 / 30, 6);
  expect(firstPicture(1.0, 1.0, 1 / 30)).toBe(1.0);
  expect(firstPicture(1.00001, 1.0, 1 / 30)).toBe(1.0);                  // rounding of the timeline, not a cut
});

test("pieces join without a gap or an overlap", () => {
  const p = pieces({ sound: "s", at: 1.23456, offset: 0.777, length: 20.5 }, SR * 8);
  expect(p.length).toBe(3);
  for (let i = 1; i < p.length; i++) {
    expect(p[i].at).toBe(p[i - 1].at + p[i - 1].n);
    expect(p[i].from).toBe(p[i - 1].from + p[i - 1].n);
  }
  expect(p.reduce((n, x) => n + x.n, 0)).toBe(Math.round(20.5 * SR));
});

test("onLine follows the corners and holds the ends", () => {
  const pts: [number, number][] = [[0, 0], [2, 0], [3, 1], [5, 1]];
  expect([-1, 1, 2.5, 4, 9].map((x) => onLine(pts, x))).toEqual([0, 0, 0.5, 1, 1]);
});
