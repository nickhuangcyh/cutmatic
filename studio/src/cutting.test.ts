import { expect, test } from "vitest";
import type { Clip } from "./api";
import { dragEdge, dropAfter, sameCut, sameMoment, snapEdge } from "./cutting";

const FPS = 30;
const clip = (id: string, at: number, from: number, to: number, more: Partial<Clip> = {}) =>
  ({ id, track: "main", media: id, at, in: from, out: to, duration: to - from, speed: 1, media_duration: 20, ...more }) as Clip;
const stops = { in: [0, 1.9, 3.2], out: [2.7, 4.1, 20], words: [[2, 2.5], [3.3, 3.9]] as [number, number][] };

test("an edge never rests inside a word, and holds near a gap", () => {
  expect(snapEdge(stops, "out", 3.6, 0.1)).toEqual({ t: 4.1, held: true });
  expect(snapEdge(stops, "out", 2.75, 0.1)).toEqual({ t: 2.7, held: true });
  expect(snapEdge(stops, "out", 3.0, 0.1)).toEqual({ t: 3.0, held: false });
  expect(snapEdge(null, "out", 3.6, 0.1)).toEqual({ t: 3.6, held: false });
});

test("a dragged edge moves by whole frames and stays in the source", () => {
  const c = clip("a", 10, 1, 4);
  const d = dragEdge(c, "out", 0.51, FPS, null, 0);
  expect(d.by * FPS).toBeCloseTo(Math.round(d.by * FPS), 6);
  expect(dragEdge(c, "out", 99, FPS, null, 0)).toMatchObject({ end: true });
  expect(dragEdge(c, "out", 99, FPS, null, 0).t).toBeLessThanOrEqual(20);
  expect(dragEdge(c, "in", -99, FPS, null, 0).t).toBeCloseTo(0);
  expect(dragEdge(c, "in", 99, FPS, null, 0).t).toBeLessThan(4);
  expect(dragEdge(clip("a", 0, 1, 4, { speed: 2 }), "out", 1, FPS, null, 0).t).toBeCloseTo(6);
});

test("a dropped clip goes to the nearest cut", () => {
  const main = [clip("a", 0, 0, 4), clip("b", 4, 0, 4), clip("c", 8, 0, 4)];
  expect(dropAfter(main, "c", 0.5)).toEqual({ after: "", at: 0 });
  expect(dropAfter(main, "c", 4.5)).toEqual({ after: "a", at: 4 });
  expect(dropAfter(main, "a", 11)).toEqual({ after: "c", at: 12 });
  expect(dropAfter(main, "b", 7.5).after).toBe("a");                    // where it already is
});

test("the playhead stays on its moment when the cut changes", () => {
  const was = [clip("a", 0, 0, 4), clip("b", 4, 1, 5), clip("c", 8, 0, 4)];
  const longer = [clip("a", 0, 0, 5), clip("b", 5, 1, 5), clip("c", 9, 0, 4)];
  expect(sameMoment(was, was, 150, FPS)).toBe(150);
  expect(sameMoment(was, longer, 150, FPS)).toBe(180);
  expect(sameMoment(was, longer, 30, FPS)).toBe(30);
  expect(sameMoment(was, [was[0], clip("c", 4, 0, 4)], 150, FPS)).toBe(120);     // its clip is gone: the next one
  const split = [was[0], clip("b", 4, 1, 2), clip("d", 5, 2, 5, { media: "b" }), was[2]];
  expect(sameMoment(was, split, 180, FPS)).toBe(180);
  expect(sameMoment(was, [was[0], clip("b", 4, 1, 1.5), clip("c", 4.5, 0, 4)], 180, FPS)).toBe(134);   // cut off: the last picture left
});

test("only a moved, trimmed or replaced item makes it another cut", () => {
  const cut = (...clips: Clip[]) => ({ fps: FPS, clips, cards: [] });
  const a = clip("a", 0, 1, 4), b = clip("b", 3, 0, 2);
  expect(sameCut(cut(a, b), cut({ ...a, text: "new" }, { ...b }))).toBe(true);
  expect(sameCut(cut(a, b), cut(a, clip("b", 3, 0, 2.5)))).toBe(false);
  expect(sameCut(cut(a, b), cut(b, a))).toBe(false);
  expect(sameCut(cut(a), { ...cut(a), cards: [{ id: "k", at: 0, duration: 2, title: "", subtitle: "", live: true }] })).toBe(false);
});
