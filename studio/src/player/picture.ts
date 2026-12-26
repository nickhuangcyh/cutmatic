import { ALL_FORMATS, EncodedPacketSink, Input, UrlSource, VideoSampleSink, type VideoSample } from "mediabunny";
import type { Span } from "../api";
import { firstPicture, spanAt, wanted } from "./maths";

interface Source { input: Input; sink: VideoSampleSink; packets: EncodedPacketSink; end: number }

const AHEAD = 8;            // decoded pictures kept ready per span: more would starve the hardware decoder's pool
const SPANS_AHEAD = 4;
const SECONDS_AHEAD = 3;
const OPEN_FILES = 40;
const STILL_LIMIT = 2000;  // ms

/** Decodes one span in order, a few pictures ahead of the playhead. */
class Reader {
  queue: VideoSample[] = [];
  done = false;
  first: number | null = null;
  private closed = false;
  private wake: (() => void) | null = null;

  constructor(readonly span: Span, readonly from: number, private source: Promise<Source>, private fps: number) {
    this.run().catch((e) => { this.done = true; if (!this.closed) console.warn(`picture ${span.clip}:`, e); });
  }

  private async run() {
    const src = await this.source;
    const first = await startOf(src, this.span);
    if (this.closed) return;
    this.first = first;
    // a hair before the picture wanted first, so rounding never starts one late
    const it = src.sink.samples(Math.max(0, wanted(first, this.from, this.span.speed, this.fps)));
    try {
      for await (const s of it) {
        if (this.closed) { s.close(); return; }
        this.queue.push(s);
        while (this.queue.length >= AHEAD && !this.closed) await new Promise<void>((r) => { this.wake = r; });
        if (this.closed) return;
      }
      this.done = true;
    } finally {
      void it.return();
    }
  }

  /** The picture for frame `k` of the span, and whether it is the right one (not a late one held). */
  at(k: number): { sample: VideoSample | null; late: boolean } {
    if (this.first === null) return { sample: null, late: !this.done };
    const t = wanted(this.first, k, this.span.speed, this.fps);
    while (this.queue.length > 1 && this.queue[1].timestamp <= t) this.queue.shift()!.close();
    this.wake?.();
    this.wake = null;
    const s = this.queue[0] ?? null;
    return { sample: s, late: !this.done && (!s || (this.queue.length === 1 && s.timestamp + s.duration <= t)) };
  }

  get ready() { return this.done || this.queue.length >= 3; }

  close() {
    this.closed = true;
    this.wake?.();
    for (const s of this.queue) s.close();
    this.queue = [];
  }
}

async function startOf(src: Source, span: Span): Promise<number> {
  const p = await src.packets.getPacket(span.src_in + 2e-5, { metadataOnly: true });
  return p ? firstPicture(span.src_in, p.timestamp, p.duration) : 0;
}

/** The sample, or an error when it takes too long. One that arrives after that is closed, not leaked. */
function inTime(p: Promise<VideoSample | null>): Promise<VideoSample | null> {
  return new Promise((ok, fail) => {
    let over = false;
    const timer = setTimeout(() => { over = true; fail(new Error("took too long")); }, STILL_LIMIT);
    p.then((s) => { clearTimeout(timer); if (over) s?.close(); else ok(s); }, (e) => { clearTimeout(timer); fail(e); });
  });
}

type Wish = number | { media: string; t: number };          // an output frame, or a moment of a source

export class Picture {
  private files = new Map<string, Promise<Source>>();
  private readers = new Map<number, Reader>();
  private spans: Span[] = [];
  private fps = 30;
  private g: CanvasRenderingContext2D;
  private still: { want: Wish | null; busy: boolean } = { want: null, busy: false };
  shown = -1;                // output frame on the canvas

  constructor(readonly canvas: HTMLCanvasElement) {
    this.g = canvas.getContext("2d", { alpha: false, desynchronized: true })!;
  }

  setCut(spans: Span[], fps: number) {
    const old = this.spans;
    this.spans = spans;
    this.fps = fps;
    for (const [i, r] of this.readers) {                    // keep what is still true (the clip on screen, mostly)
      if (JSON.stringify(old[i]) !== JSON.stringify(spans[i])) { r.close(); this.readers.delete(i); }
    }
  }

  private open(media: string): Promise<Source> {
    let f = this.files.get(media);
    if (f) { this.files.delete(media); this.files.set(media, f); return f; }
    f = (async () => {
      const input = new Input({
        formats: ALL_FORMATS,
        source: new UrlSource(new URL(`/media/picture/${encodeURIComponent(media)}`, location.href), { maxCacheSize: 24 * 2 ** 20 }),
      });
      const track = await input.getPrimaryVideoTrack();
      if (!track) throw new Error(`${media} has no picture`);
      return { input, sink: new VideoSampleSink(track), packets: new EncodedPacketSink(track), end: await track.computeDuration() };
    })();
    f.catch(() => this.files.delete(media));
    this.files.set(media, f);
    if (this.files.size > OPEN_FILES) {
      const busy = new Set([...this.readers.values()].map((r) => r.span.media));
      for (const [k, v] of this.files) {
        if (this.files.size <= OPEN_FILES) break;
        if (k !== media && !busy.has(k)) { this.files.delete(k); v.then((s) => s.input.dispose(), () => {}); }
      }
    }
    return f;
  }

  /** Have readers running for the span at `f` and the next ones. */
  prime(f: number) {
    const i = spanAt(this.spans, f);
    const until = f + SECONDS_AHEAD * this.fps;
    for (const [k, r] of this.readers) {
      if (k < i || k > i + SPANS_AHEAD || (k === i && f - r.span.f0 < r.from)) { r.close(); this.readers.delete(k); }
    }
    for (let k = i; k < this.spans.length && k <= i + SPANS_AHEAD && this.spans[k].f0 < until; k++) {
      const s = this.spans[k];
      if (s.media && !this.readers.has(k)) {
        this.readers.set(k, new Reader(s, k === i ? f - s.f0 : 0, this.open(s.media), this.fps));
      }
    }
  }

  ready(f: number): boolean {
    const i = spanAt(this.spans, f);
    return !this.spans[i]?.media || !!this.readers.get(i)?.ready;
  }

  halt() {
    for (const r of this.readers.values()) r.close();
    this.readers.clear();
  }

  /** While playing: put output frame `f` on the canvas. False when the right picture was not ready. */
  draw(f: number): boolean {
    const i = spanAt(this.spans, f), s = this.spans[i];
    if (!s) return true;
    if (!s.media) { this.paint(null); this.shown = f; return true; }
    const got = this.readers.get(i)?.at(f - s.f0);
    if (got?.sample) { this.paint(got.sample); this.shown = f; }
    return !!got && !got.late;
  }

  /** While stopped: show output frame `f`. Only the latest wish counts, so scrubbing never queues up. */
  async show(f: Wish): Promise<void> {
    this.still.want = f;
    if (this.still.busy) return;
    this.still.busy = true;
    try {
      while (this.still.want !== null) {
        const want = this.still.want;
        this.still.want = null;
        const s = typeof want === "number" ? this.spans[spanAt(this.spans, want)] : null;
        const media = typeof want === "number" ? s?.media : want.media;
        if (!media) { this.paint(null); if (typeof want === "number") this.shown = want; continue; }
        for (let tries = 0; tries < 2; tries++) {
          try {
            const pic = await inTime(typeof want === "number" ? this.decode(s!, want - s!.f0)
              : this.open(media).then((x) => x.sink.getSample(Math.max(0, Math.min(want.t, x.end - 1e-3)))));
            if (pic) { this.paint(pic); pic.close(); this.shown = typeof want === "number" ? want : -1; }
            break;
          } catch (e) {
            console.warn(`picture ${media}:`, e);
            this.forget(media);                          // a decoder that hangs or fails: start afresh once
          }
        }
      }
    } finally {
      this.still.busy = false;
    }
  }

  private async decode(s: Span, k: number): Promise<VideoSample | null> {
    const src = await this.open(s.media!);
    const t = Math.min(wanted(await startOf(src, s), k, s.speed, this.fps), src.end - 1e-3);
    return src.sink.getSample(Math.max(0, t));
  }

  private forget(media: string) {
    const f = this.files.get(media);
    this.files.delete(media);
    for (const [k, r] of this.readers) if (r.span.media === media) { r.close(); this.readers.delete(k); }
    f?.then((x) => x.input.dispose(), () => {});
  }

  cancelStill() { this.still.want = null; }

  private paint(s: VideoSample | null) {
    const { width: W, height: H } = this.canvas;
    this.g.fillStyle = "#000";
    if (!s) { this.g.fillRect(0, 0, W, H); return; }
    const k = Math.min(W / s.displayWidth, H / s.displayHeight);
    const w = Math.round(s.displayWidth * k), h = Math.round(s.displayHeight * k);
    if (w < W || h < H) this.g.fillRect(0, 0, W, H);
    s.draw(this.g, (W - w) >> 1, (H - h) >> 1, w, h);
  }
}
