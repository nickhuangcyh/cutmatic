import type { Levels, Music, Sound as Voice, View } from "../api";
import { SR, db, onLine, pieces, type Piece } from "./maths";

const AHEAD = 5;            // s of sound put on the audio clock in advance
const PIECE = SR * 8;
const KEEP = 60;            // pieces kept in memory after they played

interface Window { key: string; pieces: Piece[]; w: Voice | Music }
interface Live { gain: GainNode; nodes: Map<string, AudioBufferSourceNode>; piece: Set<string> }

/** Plays the cut's sound on the audio clock, which is also the clock the picture follows. */
export class SoundTrack {
  readonly ctx = new AudioContext({ sampleRate: SR, latencyHint: "interactive" });
  private bus = { voice: this.ctx.createGain(), ambience: this.ctx.createGain(), music: this.ctx.createGain(), steady: this.ctx.createGain() };
  private master = this.ctx.createGain();
  private meter = this.ctx.createAnalyser();
  private windows: Window[] = [];
  private live = new Map<string, Live>();
  private buffers = new Map<string, Promise<AudioBuffer>>();
  private view: View | null = null;
  private zero: number | null = null;    // audio-clock time of output second 0 while playing

  constructor() {
    const b = this.bus;
    for (const n of [b.voice, b.ambience, b.music, b.steady]) n.connect(this.master);
    // peaks over full scale are rounded off instead of cracking: straight up to 0.8, never above 1
    const pre = this.ctx.createGain(), shape = this.ctx.createWaveShaper();
    pre.gain.value = 0.25;
    shape.curve = Float32Array.from({ length: 8193 }, (_, i) => {
      const x = (i / 4096 - 1) * 4, a = Math.abs(x);
      return Math.sign(x) * (a <= 0.8 ? a : 0.8 + 0.2 * Math.tanh((a - 0.8) / 0.2));
    });
    this.master.connect(pre).connect(shape).connect(this.meter).connect(this.ctx.destination);
  }

  setCut(v: View) {
    this.view = v;
    this.windows = [
      ...v.sounds.map((w) => ({ w, pieces: pieces(w, PIECE), key: `${w.sound}|${w.at}|${w.offset}|${w.length}|${w.fade_in}|${w.fade_out}` })),
      ...v.music.map((w) => ({ w, pieces: pieces(w, PIECE), key: `${w.sound}|${w.title}|${w.at}|${w.offset}|${w.length}` })),
    ];
    this.setLevels(v.levels);
    if (this.zero === null) return;
    const keep = new Set(this.windows.map((w) => w.key));
    for (const [k, l] of this.live) if (!keep.has(k)) { this.stop(l); this.live.delete(k); }
    this.duck();
    this.schedule();
  }

  private setLevels(l: Levels | null) {
    const set = (p: AudioParam, x: number) => p.setTargetAtTime(db(x), this.ctx.currentTime, 0.02);
    // not measured yet: about right for camera sound, until the server has the numbers
    set(this.bus.voice.gain, l?.voice_db ?? 8);
    set(this.bus.ambience.gain, l?.ambience_db ?? 4);
    set(this.master.gain, l?.master_db ?? 0);
  }

  private own(w: Voice | Music): number {
    return db(w.gain_db + ("block" in w ? this.view?.levels?.music_db[w.block] ?? -12 : 0));
  }

  private load(p: Piece): Promise<AudioBuffer> {
    let b = this.buffers.get(p.key);
    if (!b) {
      b = (async () => {
        const r = await fetch(`/media/sound/${encodeURIComponent(p.sound)}`, {
          headers: { Range: `bytes=${p.from * 4}-${(p.from + p.n) * 4 - 1}` },
        });
        if (r.status !== 206) throw new Error(`sound ${p.sound}: ${r.status}`);
        const raw = new Int16Array((await r.arrayBuffer()).slice(0, p.n * 4));
        const out = this.ctx.createBuffer(2, Math.max(1, raw.length >> 1), SR);
        const l = out.getChannelData(0), q = out.getChannelData(1);
        for (let i = 0; i < raw.length >> 1; i++) { l[i] = raw[2 * i] / 32768; q[i] = raw[2 * i + 1] / 32768; }
        return out;
      })();
      b.catch(() => this.buffers.delete(p.key));
      this.buffers.set(p.key, b);
      if (this.buffers.size > KEEP) this.buffers.delete(this.buffers.keys().next().value!);
    }
    return b;
  }

  private near(from: number, to: number): [Window, Piece][] {
    const out: [Window, Piece][] = [];
    for (const w of this.windows) for (const p of w.pieces) if (p.at < to * SR && p.at + p.n > from * SR) out.push([w, p]);
    return out;
  }

  /** Load what sounds in the first moments after `t`. */
  async prime(t: number): Promise<void> {
    await Promise.allSettled(this.near(t, t + 1).map(([, p]) => this.load(p)));
  }

  /** Start at output second `t`; the returned clock says which output second is heard now. */
  start(t: number): void {
    this.halt();
    this.zero = this.ctx.currentTime + 0.06 - t;
    this.duck();
    this.schedule();
  }

  halt(): void {
    this.zero = null;
    for (const l of this.live.values()) this.stop(l);
    this.live.clear();
  }

  private stop(l: Live) {
    const now = this.ctx.currentTime;
    l.gain.gain.cancelScheduledValues(now);
    l.gain.gain.setTargetAtTime(0, now, 0.004);
    for (const n of l.nodes.values()) n.stop(now + 0.03);
  }

  now(): number {
    if (this.zero === null) return 0;
    const o = this.ctx.getOutputTimestamp();
    const heard = o.contextTime && o.performanceTime
      ? Math.min(o.contextTime + (performance.now() - o.performanceTime) / 1000, this.ctx.currentTime)
      : this.ctx.currentTime - (this.ctx.outputLatency || 0);
    return heard - this.zero;
  }

  /** Put everything that starts within the next seconds on the audio clock. Call it often. */
  schedule(): void {
    if (this.zero === null) return;
    const t = this.ctx.currentTime - this.zero;
    for (const [win, p] of this.near(t, t + AHEAD)) {
      let l = this.live.get(win.key);
      if (!l) { l = this.voiceFor(win); this.live.set(win.key, l); }
      if (l.piece.has(p.key)) continue;
      l.piece.add(p.key);
      const mine = l, zero = this.zero;
      this.load(p).then((buf) => {
        if (this.zero !== zero || this.live.get(win.key) !== mine) return;
        const at = zero + p.at / SR, late = Math.max(0, this.ctx.currentTime + 0.005 - at);
        if (late >= buf.duration) return;
        const n = this.ctx.createBufferSource();
        n.buffer = buf;
        n.connect(mine.gain);
        n.start(at + late, late);
        mine.nodes.set(p.key, n);
        n.onended = () => mine.nodes.delete(p.key);
      }, () => mine.piece.delete(p.key));
    }
    for (const k of this.live.keys()) {
      const w = this.windows.find((x) => x.key === k)?.w;
      if (w && w.at + w.length < t - 1) this.live.delete(k);
    }
  }

  private voiceFor(win: Window): Live {
    const gain = this.ctx.createGain(), g = gain.gain, w = win.w, z = this.zero!, own = this.own(w);
    const now = this.ctx.currentTime;
    if ("block" in w) {
      gain.connect(w.ducked ? this.bus.music : this.bus.steady);
      g.value = own;
    } else {
      gain.connect(this.bus[w.role]);
      const a = z + w.at, b = a + w.length;
      const up = Math.min(1, Math.max(0, (now - a) / (w.fade_in || 1e-6)));
      g.setValueAtTime(up * own, Math.max(now, a));
      if (up < 1) g.linearRampToValueAtTime(own, a + w.fade_in);
      if (b - w.fade_out > now) { g.setValueAtTime(own, b - w.fade_out); g.linearRampToValueAtTime(0, b); }
    }
    return { gain, nodes: new Map(), piece: new Set() };
  }

  /** The music's way down under talking and back up, as in the mix: straight lines in dB. */
  private duck() {
    const v = this.view, g = this.bus.music.gain, now = this.ctx.currentTime;
    if (!v || this.zero === null) return;
    const level = (x: number) => db(-(v.mix.music_up + (v.mix.duck - v.mix.music_up) * x));
    const t = now - this.zero;
    this.bus.steady.gain.setTargetAtTime(db(-v.mix.music_up), now, 0.01);
    g.cancelScheduledValues(now);
    g.setValueAtTime(level(onLine(v.duck, t)), now);
    for (const [x, y] of v.duck) if (x > t) g.exponentialRampToValueAtTime(level(y), this.zero + x);
  }

  /** Peak of the last moment, 0..1. */
  level(): number {
    const x = new Float32Array(this.meter.fftSize);
    this.meter.getFloatTimeDomainData(x);
    return x.reduce((m, s) => Math.max(m, Math.abs(s)), 0);
  }
}
