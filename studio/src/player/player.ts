import type { View } from "../api";
import { sameMoment } from "../cutting";
import { Picture } from "./picture";
import { SoundTrack } from "./sound";

export interface Stats { frames: number; late: number; skipped: number; worst: number; lateAt: number[]; startMs: number }

/** Plays the cut. The audio clock leads; every screen refresh shows the frame being heard. */
export class Player {
  readonly picture: Picture;
  readonly sound = new SoundTrack();
  frame = 0;
  playing = false;
  stats: Stats = { frames: 0, late: 0, skipped: 0, worst: 0, lateAt: [], startMs: 0 };
  view: View | null = null;              // the cut being played
  private listeners = new Set<() => void>();
  private run = 0;                       // changes on every start / stop: an old loop sees it and ends
  private warm: ReturnType<typeof setTimeout> | undefined;

  constructor(canvas: HTMLCanvasElement) { this.picture = new Picture(canvas); }

  subscribe = (fn: () => void) => { this.listeners.add(fn); return () => { this.listeners.delete(fn); }; };
  private tell() { for (const fn of this.listeners) fn(); }

  setCut(v: View) {
    if (v === this.view) return;
    const first = !this.view, frame = this.view ? sameMoment(this.view.clips, v.clips, this.frame, v.fps) : this.frame;
    const jumps = this.playing && frame !== this.frame;    // the clock runs in seconds of video: start it again from the new place
    if (jumps) this.halt();
    this.view = v;
    this.picture.setCut(v.spans, v.fps);
    this.sound.setCut(v);
    this.frame = Math.min(frame, Math.max(0, v.frames - 1));
    if (jumps) void this.play();
    else if (this.playing) this.picture.prime(this.frame);
    else { void this.picture.show(this.frame); if (first) this.warmUp(); }
    this.tell();
  }

  seek(frame: number) {
    if (!this.view) return;
    const f = Math.max(0, Math.min(this.view.frames - 1, Math.round(frame)));
    const was = this.playing;
    if (was) this.halt();
    this.frame = f;
    if (was) void this.play();
    else { void this.picture.show(f); this.warmUp(); }
    this.tell();
  }

  /** Once the playhead rests, get ready to play from there, so play answers at once. */
  private warmUp() {
    clearTimeout(this.warm);
    this.warm = setTimeout(() => {
      if (this.playing) return;
      this.picture.halt();
      this.picture.prime(this.frame);
      void this.sound.prime(this.frame / this.view!.fps);
    }, 150);
  }

  /** While an edge is dragged: the picture at a source second. `null` goes back to the playhead. */
  peek(at: { media: string; t: number } | null) {
    if (at) { if (this.playing) this.pause(); clearTimeout(this.warm); }
    void this.picture.show(at ?? this.frame);
    if (!at) this.warmUp();
  }

  toggle() { if (this.playing) this.pause(); else void this.play(); }

  async play() {
    const v = this.view;
    if (!v || this.playing) return;
    const asked = performance.now(), run = ++this.run;
    clearTimeout(this.warm);
    if (this.frame >= v.frames - 1) this.frame = 0;
    this.playing = true;
    this.tell();
    await this.sound.ctx.resume();
    this.picture.cancelStill();
    this.picture.prime(this.frame);
    const soundReady = this.sound.prime(this.frame / v.fps);
    const until = performance.now() + 3000;
    while (run === this.run && !this.picture.ready(this.frame) && performance.now() < until) await new Promise((r) => setTimeout(r, 5));
    await Promise.race([soundReady, new Promise((r) => setTimeout(r, 1000))]);
    if (run !== this.run) return;
    this.stats = { frames: 0, late: 0, skipped: 0, worst: 0, lateAt: [], startMs: Math.round(performance.now() - asked) };
    this.sound.start(this.frame / v.fps);
    let last = -1, fed = 0;
    const from = this.frame;
    const step = () => {
      if (run !== this.run || !this.view) return;
      const f = Math.max(from, Math.floor(this.sound.now() * this.view.fps + 1e-6));
      if (f >= this.view.frames) { this.pause(); return; }
      if (f !== last) {
        this.frame = f;
        this.picture.prime(f);
        const ok = this.picture.draw(f);
        const s = this.stats;
        s.frames++;
        if (!ok) { s.late++; if (s.lateAt.length < 200) s.lateAt.push(f); }
        if (last >= 0 && f > last + 1) { s.skipped += f - last - 1; s.worst = Math.max(s.worst, f - last - 1); }
        last = f;
        this.tell();
      }
      if (performance.now() - fed > 200) { fed = performance.now(); this.sound.schedule(); }
      requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  }

  private halt() {
    this.run++;
    this.playing = false;
    this.sound.halt();
    this.picture.halt();
  }

  pause() {
    if (!this.playing) return;
    this.halt();
    void this.picture.show(this.frame);
    this.warmUp();
    this.tell();
  }
}
