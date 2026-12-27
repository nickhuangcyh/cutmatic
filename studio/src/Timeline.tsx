import { memo, useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import type { Cutter } from "./App";
import { getStops, peaks, type Card, type Change, type Clip, type Op, type Picked, type Sound, type View } from "./api";
import { dragEdge, dropAfter, endOf, nearest, sameCut, type Stops } from "./cutting";
import { clock, t } from "./i18n";
import { carried } from "./Library";
import type { Player } from "./player/player";

const swallow = (e: Event) => { e.stopPropagation(); e.preventDefault(); };
const HEAD = 76;                       // px of track names on the left
const MAX_ZOOM = 240;                  // px per second

/** Items on as few rows as needed so none overlap; a later one that overlaps goes above. */
function rows<T extends { at: number; duration: number }>(items: T[]): { item: T; row: number }[] {
  const ends: number[] = [];
  return [...items].sort((a, b) => a.at - b.at).map((item) => {
    let row = ends.findIndex((e) => e <= item.at + 1e-6);
    if (row < 0) row = ends.length;
    ends[row] = item.at + item.duration;
    return { item, row };
  });
}

const Wave = memo(function Wave({ sound, zoom, tone }: { sound: Pick<Sound, "sound" | "offset" | "length">; zoom: number; tone: string }) {
  const ref = useRef<HTMLCanvasElement>(null);
  const [data, setData] = useState<Uint8Array | null>(null);
  const width = Math.max(1, Math.min(4096, Math.round(sound.length * zoom)));
  useEffect(() => {
    let on = true;
    peaks(sound.sound).then((p) => on && setData(p), () => {});
    return () => { on = false; };
  }, [sound.sound]);
  useLayoutEffect(() => {
    const g = ref.current?.getContext("2d");
    if (!g) return;
    const H = g.canvas.height;
    g.clearRect(0, 0, width, H);
    if (!data) return;
    g.fillStyle = tone;
    const per = (sound.length * 50) / width, from = sound.offset * 50;
    for (let x = 0; x < width; x++) {
      let m = 0;
      for (let i = Math.floor(from + x * per); i <= from + (x + 1) * per; i++) m = Math.max(m, data[i] ?? 0);
      const h = Math.max(1, (m / 255) * H);
      g.fillRect(x, (H - h) / 2, 1, h);
    }
  }, [data, width, sound.offset, sound.length, tone]);
  return <canvas ref={ref} width={width} height={30} />;
});

interface Props { view: View; player: Player; picked: Picked | null; pick: (p: Picked) => void; change: Change; cut: Cutter | null }

/** A clip being dragged by an edge or as a whole. Movement itself goes through CSS variables, not through React. */
interface Drag { clip: Clip; how: "in" | "out" | "move" }

/** A place card, dragged like a clip: its "source" is the video itself. */
const asClip = (c: Card) => ({ id: c.id, track: "card", at: c.at, duration: c.duration, in: c.at, out: c.at + c.duration, speed: 1, media: "", media_duration: null, role: "mute" }) as unknown as Clip;

/** Where a shot dragged from the library would land. */
interface Target { op: Op; clip?: string; line?: number }

export function Timeline({ view, player, picked, pick, change, cut }: Props) {
  const tracks = useRef<HTMLDivElement>(null);
  const [drag, setDrag] = useState<Drag | null>(null);
  const stopDrag = useRef<(() => void) | null>(null);
  const anchor = useRef<{ clip: string; x: number } | null>(null);     // after a drop: keep this clip's end where it is on screen
  const scroll = useRef<HTMLDivElement>(null);
  const head = useRef<HTMLDivElement>(null);
  const shown = useRef(0);
  const [zoom, setZoom] = useState(0);
  const [win, setWin] = useState({ x: 0, w: 1200 });
  const fit = Math.max(0.2, (win.w - HEAD - 24) / view.duration);
  const px = zoom || Math.max(fit, 14);
  const pxRef = useRef(px);
  pxRef.current = px;

  const look = useCallback(() => {
    const s = scroll.current!;
    setWin((o) => (Math.abs(o.x - s.scrollLeft) < 100 && o.w === s.clientWidth ? o : { x: s.scrollLeft, w: s.clientWidth }));
  }, []);
  useLayoutEffect(() => {
    look();
    const ro = new ResizeObserver(look);
    ro.observe(scroll.current!);
    return () => ro.disconnect();
  }, [look]);

  const zoomTo = useCallback((next: number, atX?: number) => {
    const s = scroll.current!, old = pxRef.current;
    const x = atX ?? Math.max(HEAD, Math.min(s.clientWidth, (player.frame / view.fps) * old + HEAD - s.scrollLeft));
    const sec = (s.scrollLeft + x - HEAD) / old;
    const z = Math.max(fit, Math.min(MAX_ZOOM, next));
    pxRef.current = z;
    setZoom(z);
    requestAnimationFrame(() => { s.scrollLeft = sec * z + HEAD - x; look(); });
  }, [fit, look, player, view.fps]);

  useEffect(() => {
    const s = scroll.current!;
    const wheel = (e: WheelEvent) => {
      if (!e.ctrlKey && !e.metaKey) return;
      e.preventDefault();
      zoomTo(pxRef.current * Math.exp(-e.deltaY * 0.01), e.clientX - s.getBoundingClientRect().left);
    };
    s.addEventListener("wheel", wheel, { passive: false });
    return () => s.removeEventListener("wheel", wheel);
  }, [zoomTo]);

  // A new cut must not make the timeline jump: something the user looks at keeps its place on the screen.
  const before = useRef({ view, frame: player.frame });
  useLayoutEffect(() => {
    const s = scroll.current!, was = before.current.view, px = pxRef.current;
    if (was !== view && !sameCut(was, view)) {             // an update without a new cut must not take a drag out of the user's hand
      const left = s.scrollLeft, on = (sec: number) => sec * px >= left && sec * px < left + s.clientWidth - HEAD;
      const now = (id: string) => view.clips.find((c) => c.id === id);
      const held = anchor.current && now(anchor.current.clip), head = before.current.frame / was.fps;
      const seen = was.clips.find((c) => c.track === "main" && on(c.at) && now(c.id));
      if (held) s.scrollLeft = endOf(held) * px - anchor.current!.x;
      else if (on(head)) s.scrollLeft = left + (player.frame / view.fps - head) * px;
      else if (seen) s.scrollLeft = left + (now(seen.id)!.at - seen.at) * px;
      anchor.current = null;
      shown.current = player.frame;
      stopDrag.current?.();
      setDrag(null);
    }
    before.current = { view, frame: player.frame };
    return player.subscribe(() => { if (player.view === view) before.current.frame = player.frame; });
  }, [view, player]);

  useLayoutEffect(() => {
    const move = () => {
      if (player.view !== view) return;                      // a new cut, not drawn yet
      const s = scroll.current, x = (player.frame / view.fps) * pxRef.current + HEAD;
      if (head.current) head.current.style.transform = `translateX(${x}px)`;
      const moved = player.frame !== shown.current;          // not when only the cut changed: the user may be looking elsewhere
      shown.current = player.frame;
      if (s && moved && (x > s.scrollLeft + s.clientWidth - 40 || x < s.scrollLeft + HEAD))
        s.scrollLeft = x - HEAD - (player.playing ? 40 : (s.clientWidth - HEAD) / 3);
    };
    move();
    return player.subscribe(move);
  }, [player, view, px]);

  /** Press on a clip: a click picks it, a drag moves it or one of its edges. */
  const grab = (e: React.PointerEvent, clip: Clip, how: Drag["how"]) => {
    const card = (clip.track as string) === "card";
    if (e.button || stopDrag.current) return;
    e.stopPropagation();
    const s = scroll.current!, box = tracks.current!, fps = view.fps, main = view.clips.filter((c) => c.track === "main");
    const x0 = e.clientX, scroll0 = s.scrollLeft;
    let x = x0, alt = e.altKey, moving = false, stops: Stops | null = null, op: Op | null = null, raf = 0;
    if (how !== "move" && clip.role === "voice") getStops(clip.media).then((v) => { stops = v; if (moving) update(); }, () => {});
    const update = () => {
      const px = pxRef.current, by = (x - x0 + s.scrollLeft - scroll0) / px, reach = 7 / px, set = (k: string, v: number) => box.style.setProperty(k, `${v}px`);
      if (how === "move") {
        set("--by", by * px);
        if (clip.track === "main") {
          const to = dropAfter(main, clip.id, clip.at + by + Math.min(clip.duration / 2, 40 / px));
          set("--drop", to.at * px + HEAD);
          const stays = to.after === (main[main.indexOf(clip) - 1]?.id ?? "");
          op = stays ? null : { op: "move_clip", clip: clip.id, after: to.after };
        } else {
          const cuts = [...main.map((c) => c.at), player.frame / fps];
          let at = Math.max(0, clip.at + by);
          const a = nearest(cuts, at), b = nearest([...cuts, view.duration], at + clip.duration);
          if (!alt && a !== undefined && Math.abs(a - at) < reach) at = a;
          else if (!alt && b !== undefined && Math.abs(b - at - clip.duration) < reach) at = Math.max(0, b - clip.duration);
          at = Math.round(at * fps) / fps;
          set("--by", (at - clip.at) * px);
          op = Math.abs(at - clip.at) < 0.5 / fps ? null : card ? { op: "set_card", card: clip.id, at } : { op: "move_clip", clip: clip.id, at };
        }
        return;
      }
      const d = dragEdge(clip, how, by, fps, alt ? null : stops, reach);
      set("--by", d.by * px);
      set("--tip", (how === "in" ? clip.at : endOf(clip)) * px + d.by * px + HEAD);
      box.toggleAttribute("data-held", d.held);
      box.dataset.tip = d.end ? t("sourceEnd") : `${(clip.duration + (how === "out" ? d.by : -d.by)).toFixed(2)} s`;
      if (!card) player.peek({ media: clip.media, t: how === "in" ? d.t + 1e-3 : d.t - (0.5 * clip.speed) / fps });
      op = !d.by ? null : card ? { op: "set_card", card: clip.id, ...(how === "in" ? { at: d.t, duration: clip.out - d.t } : { duration: d.t - clip.in }) } : { op: "trim_clip", clip: clip.id, [how]: d.t, snap: !alt };
    };
    const roll = () => {                                     // near a side: the timeline moves along
      const r = s.getBoundingClientRect(), over = x > r.right - 40 ? x - r.right + 40 : x < r.left + HEAD + 40 ? x - r.left - HEAD - 40 : 0;
      if (over) { s.scrollLeft += Math.max(-24, Math.min(24, over / 2)); update(); }
      raf = requestAnimationFrame(roll);
    };
    const move = (m: PointerEvent) => {
      x = m.clientX;
      alt = m.altKey;
      if (!moving) {
        if (Math.abs(x - x0) < 4) return;
        moving = true;
        for (const k of ["--by", "--drop"]) box.style.setProperty(k, "0px");
        pick({ kind: card ? "card" : "clip", id: clip.id });
        setDrag({ clip, how });
        raf = requestAnimationFrame(roll);
      }
      update();
    };
    const end = () => {
      cancelAnimationFrame(raf);
      window.removeEventListener("pointermove", move);
      window.removeEventListener("pointerup", up);
      window.removeEventListener("pointercancel", cancel);
      window.removeEventListener("keydown", key, true);
      stopDrag.current = null;
      box.removeAttribute("data-held");
      delete box.dataset.tip;
      if (moving) window.addEventListener("click", swallow, { capture: true, once: true });     // the release is not a click
      setTimeout(() => window.removeEventListener("click", swallow, true));
    };
    const cancel = () => { end(); if (moving) { setDrag(null); player.peek(null); } };
    const up = async () => {
      end();
      if (!moving) return;
      if (how !== "move") {
        const shownEnd = endOf(clip) + (how === "out" ? Number.parseFloat(box.style.getPropertyValue("--by")) / pxRef.current : 0);
        anchor.current = { clip: clip.id, x: shownEnd * pxRef.current - s.scrollLeft };
      }
      const ok = op && (await change([op]));
      // done: the new cut takes the drag's place when it arrives; refused or nothing to do: back as it was
      setTimeout(() => { setDrag((d) => (d?.clip === clip ? null : d)); anchor.current = null; }, ok ? 1500 : 0);
      player.peek(null);
    };
    const key = (k: KeyboardEvent) => {
      if (k.key === "Escape") { k.preventDefault(); k.stopPropagation(); cancel(); }
    };
    stopDrag.current = cancel;
    window.addEventListener("pointermove", move);
    window.addEventListener("pointerup", up);
    window.addEventListener("pointercancel", cancel);
    window.addEventListener("keydown", key, true);
  };

  // a shot from the library over the timeline: on a clip it replaces it, at a cut it goes in between, elsewhere it lies over the picture
  const [target, setTarget] = useState<Target | null>(null);
  const aim = (e: React.DragEvent): Target | null => {
    const shot = carried.shot, box = tracks.current;
    if (!shot || !box) return null;
    const sec = (e.clientX - box.getBoundingClientRect().left - HEAD) / px, id = (e.target as HTMLElement).closest<HTMLElement>("[data-clip]")?.dataset.clip;
    const over = view.clips.find((c) => c.id === id);
    if (over?.track === "main") {
      const near = Math.min(12, (over.duration * px) / 4) / px, main = view.clips.filter((c) => c.track === "main");
      if (sec - over.at < near) return { op: { op: "add_clip", shot: shot.shot, after: main[main.indexOf(over) - 1]?.id ?? "" }, line: over.at };
      if (endOf(over) - sec < near) return { op: { op: "add_clip", shot: shot.shot, after: over.id }, line: endOf(over) };
    }
    if (over) return { op: { op: "replace_clip", clip: over.id, shot: shot.shot }, clip: over.id };
    if (sec < 0 || sec > view.duration) return null;
    const cuts = view.clips.filter((c) => c.track === "main").map((c) => c.at), n = nearest(cuts, sec);
    const at = !e.altKey && n !== undefined && Math.abs(n - sec) < 7 / px ? n : sec;
    return { op: { op: "add_clip", shot: shot.shot, at }, line: at };
  };
  const over = (e: React.DragEvent) => {
    const to = aim(e);
    if (to) { e.preventDefault(); e.dataTransfer.dropEffect = "copy"; }
    setTarget((o) => (o?.clip === to?.clip && o?.line === to?.line && !o === !to ? o : to));
  };
  const drop = async (e: React.DragEvent) => {
    const to = aim(e);
    setTarget(null);
    if (!to) return;
    e.preventDefault();
    const got = await change([to.op]);
    if (got) pick({ kind: "clip", id: got.made?.[0] ?? to.clip! });
  };

  const scrub = (e: React.PointerEvent) => {
    if (e.button) return;
    const el = e.currentTarget as HTMLElement;
    const go = (x: number) => player.seek(((x - el.getBoundingClientRect().left) / px) * view.fps);
    el.setPointerCapture(e.pointerId);
    go(e.clientX);
    el.onpointermove = (m) => go(m.clientX);
    el.onpointerup = el.onpointercancel = () => { el.onpointermove = null; };
  };

  const a = (win.x - 600) / px, b = (win.x + win.w + 600) / px;
  const seen = <T extends { at: number }>(x: T, d: number) => x.at < b && x.at + d > a;
  const overlay = useMemo(() => rows(view.clips.filter((c) => c.track === "overlay")), [view]);
  const cards = useMemo(() => rows(view.cards), [view]);
  const lanes = useMemo(() => {
    const by = (r: string) => rows(view.sounds.filter((s) => s.role === r).map((s) => ({ ...s, duration: s.length })));
    return { voice: by("voice"), ambience: by("ambience"), music: rows(view.music.map((m) => ({ ...m, duration: m.length }))) };
  }, [view]);
  const step = [0.5, 1, 2, 5, 10, 15, 30, 60, 120, 300].find((s) => s * px >= 70) ?? 600;
  const box = (at: number, d: number, row = 0, h = 0) => ({ left: at * px, width: Math.max(2, d * px - 1), top: row * h || undefined });
  const height = (r: { row: number }[], h: number) => (Math.max(0, ...r.map((x) => x.row)) + 1) * h;
  const choose = (id: string, at: number, kind: Picked["kind"] = "clip") => { pick({ kind, id }); player.seek(Math.ceil(at * view.fps - 1e-3)); };

  // while a main clip's end is dragged, everything after it moves along
  const later = (at: number) => (drag?.how === "out" && drag.clip.track === "main" && at >= endOf(drag.clip) - 1e-3 ? "later" : undefined);
  const block = (c: Clip, row = 0) => (
    <button key={c.id} data-clip={c.id} className={`clip ${c.track} ${drag?.clip.id === c.id ? `drag-${drag.how}` : later(c.at) ?? ""} ${target?.clip === c.id ? "target" : ""}`}
            aria-pressed={picked?.kind === "clip" && picked.id === c.id} style={box(c.at, c.duration, row, 40)}
            title={drag ? undefined : `${c.id} ${c.label}\n${c.text || c.summary}\n\n${t("dragTip")}`} onClick={() => choose(c.id, c.at)}
            onPointerDown={(e) => grab(e, c, "move")}>
      {c.duration * px > 90 && <img src={`/media/thumb/${encodeURIComponent(c.media)}?t=${c.in.toFixed(1)}`} alt="" loading="lazy" draggable={false} />}
      {c.duration * px > 26 && <span>{c.id}<em>{c.text || c.summary}</em></span>}
      {c.duration * px > 14 && (["in", "out"] as const).map((k) => <i key={k} className={`edge ${k}`} onPointerDown={(e) => grab(e, c, k)}
        onPointerEnter={() => { if (c.role === "voice") getStops(c.media).catch(() => {}); }} />)}
    </button>
  );

  return (
    <section className="timeline">
      <div className="zoom tools">
        <button onClick={() => cut?.trim("in")} title={t("trimStartTip")}>{t("trimStart")}</button>
        <button onClick={() => cut?.split()} title={t("splitTip")}>{t("split")}</button>
        <button onClick={() => cut?.trim("out")} title={t("trimEndTip")}>{t("trimEnd")}</button>
        <button onClick={() => cut?.remove()} disabled={!picked || picked.kind === "music"} title={t("removeTip")}>{t("remove")}</button>
        <button onClick={() => cut?.card()} title={t("addCardTip")}>{t("addCard")}</button>
      </div>
      <div className="zoom">
        <button onClick={() => zoomTo(px / 1.6)} aria-label={t("zoomOut")}>−</button>
        <button onClick={() => zoomTo(px * 1.6)} aria-label={t("zoomIn")}>+</button>
        <button onClick={() => zoomTo(fit)}>{t("fit")}</button>
      </div>
      <div className="scroll" ref={scroll} onScroll={look} onDragOver={over} onDrop={(e) => void drop(e)}
           onDragLeave={(e) => { if (!e.currentTarget.contains(e.relatedTarget as Node | null)) setTarget(null); }}>
        <div className="tracks" ref={tracks} data-drag={drag?.how} style={{ width: view.duration * px + HEAD + 24 }}>
          <div className="track ruler"><b /><div onPointerDown={scrub}>
            {Array.from({ length: Math.ceil(view.duration / step) }, (_, i) => i * step).filter((s) => s > a - step && s < b)
              .map((s) => <time key={s} style={{ left: s * px }}>{clock(s)}</time>)}
          </div></div>
          <div className="track scenes"><b>{t("scenes")}</b><div>
            {view.scenes.map((s) => <button key={s.id} className={later(s.start)} style={box(s.start, s.end - s.start)} title={`${s.id} ${s.title}`}
                                           onClick={() => player.seek(Math.ceil(s.start * view.fps - 1e-3))}><span>{s.id} {s.title}</span></button>)}
          </div></div>
          {cards.length > 0 && <div className="track cards"><b>{t("cards")}</b><div style={{ height: height(cards, 22) }}>
            {cards.map(({ item: c, row }) => <button key={c.id} className={drag?.clip.id === c.id ? `drag-${drag.how}` : later(c.at)} style={box(c.at, c.duration, row, 22)} title={`${c.title} ${c.subtitle}`}
                                                    data-card={c.id} aria-pressed={picked?.kind === "card" && picked.id === c.id}
                                                    onPointerDown={(e) => grab(e, asClip(c), "move")}
                                                    onClick={() => { pick({ kind: "card", id: c.id }); player.seek(Math.ceil((c.at + 0.8) * view.fps)); }}><span>{c.title}</span>
              {c.duration * px > 20 && (["in", "out"] as const).map((k) => <i key={k} className={`edge ${k}`} onPointerDown={(e) => grab(e, asClip(c), k)} />)}</button>)}
          </div></div>}
          <div className="track subs"><b>{t("captions")}</b><div>
            {view.cues.filter((c) => c.start < b && c.end > a).map((c) => (
              <button key={c.id} className={later(c.start)} style={box(c.start, c.end - c.start)} title={c.text} tabIndex={-1}
                      onClick={() => player.seek(Math.ceil(c.start * view.fps))}><span>{c.text}</span></button>))}
          </div></div>
          {overlay.length > 0 && <div className="track picture"><b>{t("broll")}</b><div style={{ height: height(overlay, 40) }}>
            {overlay.filter(({ item }) => seen(item, item.duration)).map(({ item, row }) => block(item, row))}
          </div></div>}
          <div className="track picture"><b>{t("main")}</b><div style={{ height: 40 }}>
            {view.clips.filter((c) => c.track === "main" && seen(c, c.duration)).map((c) => block(c))}
          </div></div>
          {(["voice", "ambience", "music"] as const).map((k) => lanes[k].length > 0 && (
            <div key={k} className={`track sound ${k}`}><b>{t(k)}</b><div style={{ height: height(lanes[k], 32) }}>
              {lanes[k].filter(({ item }) => seen(item, item.length)).map(({ item, row }) => (
                <button key={`${"clip" in item ? item.clip : item.block}`} className={`wave ${later(item.at) ?? ""}`} style={box(item.at, item.length, row, 32)}
                        title={"title" in item ? item.title : item.clip} data-block={"block" in item ? item.block : undefined}
                        aria-pressed={picked?.id === ("clip" in item ? item.clip : item.block)}
                        onClick={(e) => ("clip" in item ? choose(item.clip, item.at) : (pick({ kind: "music", id: item.block }),
                          player.seek(((e.clientX - e.currentTarget.parentElement!.getBoundingClientRect().left) / px) * view.fps)))}>
                  <Wave sound={item} zoom={px} tone={k === "voice" ? "#9ad7b0" : k === "music" ? "#c9b2f0" : "#8fb3c7"} />
                  {"title" in item && <span>{item.block} {item.title}</span>}
                </button>))}
            </div></div>))}
          {drag?.how === "move" && drag.clip.track === "main" && <div className="drop" />}
          {target?.line !== undefined && <div className="drop" style={{ left: target.line * px + HEAD }} />}
          <div className="playhead" ref={head} />
        </div>
      </div>
    </section>
  );
}
