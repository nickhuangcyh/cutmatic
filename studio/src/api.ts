import type { Stops } from "./cutting";

/** What the server says about the cut (skills/media/video-studio/scripts/view.py). Seconds unless named otherwise. */
export interface Span { f0: number; frames: number; clip: string | null; media: string | null; src_in: number; speed: number }
export interface Sound {
  sound: string; at: number; offset: number; length: number; gain_db: number;
  clip: string; role: "voice" | "ambience"; clip_gain_db: number; fade_in: number; fade_out: number;
}
export interface Music {
  sound: string; at: number; offset: number; length: number; gain_db: number;
  block: string; ducked: boolean; title: string;
}
export interface Clip {
  id: string; scene?: string; track: "main" | "overlay"; media: string; label: string; at: number; duration: number;
  in: number; out: number; speed: number; role: string; has_sound: boolean; media_duration: number | null; text: string; summary: string; reason: string;
}
export interface Cue { id: string; start: number; end: number; text: string; low?: boolean; scene?: string }
export interface Card { id: string; at: number; duration: number; title: string; subtitle: string; live: boolean }
export interface Scene { id: string; title: string; start: number; end: number }
export interface Levels { voice_db: number; ambience_db: number; music_db: Record<string, number>; master_db: number }
export interface Mix { duck: number; music_up: number; ambience: number; voice: "light" | "strong" | "none" }
/** An edit command (shared/schemas/studio-op.schema.json). */
export type Op =
  | { op: "set_mix"; music_up_db?: number; duck_db?: number; ambience_db?: number; voice?: Mix["voice"] }
  | { op: "set_clip_audio"; clip: string; gain_db?: number; role?: string }
  | { op: "set_music_gain"; block: string; gain_db: number }
  | { op: "set_caption"; id: string; text: string }
  | { op: "trim_clip"; clip: string; in?: number; out?: number; snap?: boolean }
  | { op: "split_clip"; clip: string; at: number; snap?: boolean }
  | { op: "cut_out"; clip: string; in: number; out: number; snap?: boolean }
  | { op: "delete_clips"; clips: string[] }
  | { op: "move_clip"; clip: string; after?: string; at?: number }
  | { op: "replace_clip"; clip: string; shot: string; in?: number; out?: number }
  | { op: "add_clip"; shot: string; at?: number; after?: string }
  | { op: "set_card"; card: string; title?: string; subtitle?: string; at?: number; duration?: number }
  | { op: "add_card"; title: string; subtitle?: string; at: number }
  | { op: "delete_card"; card: string };
export interface Step { n: number; by: "user" | "agent"; label?: string; ops: Op[]; made?: string[] }
/** Make a change. False: refused; else what it added. */
export type Change = (ops: Op[]) => Promise<false | { made?: string[] }>;
/** The export that runs, or the last one (skills/media/video-studio/scripts/exporting.py). */
export interface Export {
  id: string; kind: "preview" | "final"; state: "running" | "done" | "failed" | "cancelled"; revision: number; step: number | null; file?: string; error?: string; warnings?: string[];
  steps: { id: "captions" | "music" | "cards" | "mix" | "render" | "qc"; state: "wait" | "run" | "done" | "skip" | "failed"; done?: number; of?: number }[];
  report?: { passed: boolean; failed: { id: string; details: string; at: number[] }[] };
}
export interface Picked { kind: "clip" | "music" | "card"; id: string }
export interface Shot {
  shot: string; media: string; label: string; start: number; end: number; best: [number, number]; shows: string; tags: string[]; said: string;
  usable: boolean; sound: boolean; made: boolean;
}
export interface View {
  seq: number; name: string; revision: number; fps: number; width: number; height: number; duration: number; frames: number;
  lock: { picture: boolean; captions: boolean };
  scenes: Scene[]; clips: Clip[]; spans: Span[]; sounds: Sound[]; music: Music[]; duck: [number, number][];
  cues: Cue[]; cards: Card[]; mix: Mix; history: { undo: Step | null; redo: Step | null };
  changed: (Step & { undone?: boolean })[];                 // since the user approved the captions
  levels: Levels | null; fitting: boolean; warnings: string[]; media_key: string;
}

export class SignedOut extends Error {}

export async function getView(): Promise<View> {
  const r = await fetch("/api/view");
  if (r.status === 401) throw new SignedOut();
  if (!r.ok) throw new Error((await r.json().catch(() => ({}))).error ?? r.statusText);
  return r.json();
}

async function post(path: string, body: unknown): Promise<{ step: Step | null }> {
  const r = await fetch(path, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) });
  if (r.status === 401) throw new SignedOut();
  if (!r.ok) throw new Error((await r.json().catch(() => ({}))).error ?? r.statusText);
  return r.json();
}
let footage: { key: string; shots: Promise<Shot[]> } | null = null;

/** Every shot of the footage; asked for again only when footage was added (`key`). */
export function getLibrary(key: string): Promise<Shot[]> {
  if (footage?.key !== key) {
    const shots = fetch("/api/library").then((r) => { if (!r.ok) throw new Error(r.statusText); return r.json() as Promise<Shot[]>; });
    shots.catch(() => { footage = null; });
    footage = { key, shots };
  }
  return footage!.shots;
}
/** One undo step, done or refused as a whole. The changed cut arrives through `follow`. */
export const sendOps = (ops: Op[]) => post("/api/ops", { ops });
export const sendUndo = (which: "undo" | "redo") => post(`/api/${which}`, {});
/** Where the user is, so an agent knows what "this" means. */
export const sendContext = (frame: number, picked: Picked | null, revision: number) => post("/api/context", { frame, picked, revision });
export const sendApproval = (kinds: ("picture" | "captions")[], revision: number) => post("/api/approve", { kinds, revision });
/** `confirmed`: the user was shown `View.changed`. */
export const startExport = (kind: Export["kind"], confirmed: boolean) => post("/api/export", { kind, confirmed });
export const cancelExport = () => post("/api/export/cancel", {});

/** Calls `onChange` when anything in the project changes, `onExport` with the export's progress, `onLink` when the server comes and goes. */
export function follow(onChange: () => void, onExport: (e: Export | null) => void, onLink: (up: boolean) => void): () => void {
  const es = new EventSource("/api/events");
  let seq = -1;
  es.onmessage = (m) => {
    const now = JSON.parse(m.data) as { seq: number; export: Export | null };
    onExport(now.export);
    if (now.seq !== seq) { seq = now.seq; onChange(); }
  };
  es.onopen = () => onLink(true);
  es.onerror = () => { seq = -1; onLink(false); };           // back again, it may be another server: ask for the cut
  return () => es.close();
}

const stopCache = new Map<string, Promise<Stops>>();

/** Where clips of this media may be cut. Kept: transcripts do not change while cutting. */
export function getStops(media: string): Promise<Stops> {
  let p = stopCache.get(media);
  if (!p) {
    p = fetch(`/api/stops/${encodeURIComponent(media)}`).then((r) => { if (!r.ok) throw new Error(r.statusText); return r.json(); });
    p.catch(() => stopCache.delete(media));
    stopCache.set(media, p);
  }
  return p;
}

const peakCache = new Map<string, Promise<Uint8Array>>();
let batch: { ids: string[]; done: Promise<Record<string, string>> } | null = null;

/** The waveform of a sound: one byte per 1/50 s. Requests made together travel together. */
export function peaks(id: string): Promise<Uint8Array> {
  let p = peakCache.get(id);
  if (!p) {
    if (!batch || batch.ids.length >= 40) {
      const b = { ids: [] as string[], done: Promise.resolve({}) as Promise<Record<string, string>> };
      b.done = new Promise((ok, fail) => setTimeout(() => {
        if (batch === b) batch = null;
        fetch(`/api/peaks?${b.ids.map((s) => `s=${encodeURIComponent(s)}`).join("&")}`).then((r) => r.json()).then(ok, fail);
      }, 30));
      batch = b;
    }
    batch.ids.push(id);
    p = batch.done.then((all) => Uint8Array.from(atob(all[id] ?? ""), (c) => c.charCodeAt(0)));
    p.catch(() => peakCache.delete(id));
    peakCache.set(id, p);
  }
  return p;
}
