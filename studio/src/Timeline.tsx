import { memo, useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { peaks, type Clip, type Picked, type Sound, type View } from "./api";
import { clock, t } from "./i18n";
import type { Player } from "./player/player";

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

interface Props { view: View; player: Player; picked: Picked | null; pick: (p: Picked) => void }

export function Timeline({ view, player, picked, pick }: Props) {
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

  useLayoutEffect(() => {
    const move = () => {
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

  const block = (c: Clip, row = 0) => (
    <button key={c.id} data-clip={c.id} className={`clip ${c.track}`} aria-pressed={picked?.kind === "clip" && picked.id === c.id} style={box(c.at, c.duration, row, 40)}
            title={`${c.id} ${c.label}\n${c.text || c.summary}`} onClick={() => choose(c.id, c.at)}>
      {c.duration * px > 90 && <img src={`/media/thumb/${encodeURIComponent(c.media)}?t=${c.in.toFixed(1)}`} alt="" loading="lazy" draggable={false} />}
      {c.duration * px > 26 && <span>{c.id}<em>{c.text || c.summary}</em></span>}
    </button>
  );

  return (
    <section className="timeline">
      <div className="zoom">
        <button onClick={() => zoomTo(px / 1.6)} aria-label={t("zoomOut")}>−</button>
        <button onClick={() => zoomTo(px * 1.6)} aria-label={t("zoomIn")}>+</button>
        <button onClick={() => zoomTo(fit)}>{t("fit")}</button>
      </div>
      <div className="scroll" ref={scroll} onScroll={look}>
        <div className="tracks" style={{ width: view.duration * px + HEAD + 24 }}>
          <div className="track ruler"><b /><div onPointerDown={scrub}>
            {Array.from({ length: Math.ceil(view.duration / step) }, (_, i) => i * step).filter((s) => s > a - step && s < b)
              .map((s) => <time key={s} style={{ left: s * px }}>{clock(s)}</time>)}
          </div></div>
          <div className="track scenes"><b>{t("scenes")}</b><div>
            {view.scenes.map((s) => <button key={s.id} style={box(s.start, s.end - s.start)} title={`${s.id} ${s.title}`}
                                           onClick={() => player.seek(Math.ceil(s.start * view.fps - 1e-3))}><span>{s.id} {s.title}</span></button>)}
          </div></div>
          {cards.length > 0 && <div className="track cards"><b>{t("cards")}</b><div style={{ height: height(cards, 22) }}>
            {cards.map(({ item: c, row }) => <button key={c.id} style={box(c.at, c.duration, row, 22)} title={`${c.title} ${c.subtitle}`}
                                                    onClick={() => player.seek(Math.ceil((c.at + 0.8) * view.fps))}><span>{c.title}</span></button>)}
          </div></div>}
          <div className="track subs"><b>{t("captions")}</b><div>
            {view.cues.filter((c) => c.start < b && c.end > a).map((c) => (
              <button key={c.id} style={box(c.start, c.end - c.start)} title={c.text} tabIndex={-1}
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
                <button key={`${"clip" in item ? item.clip : item.block}`} className="wave" style={box(item.at, item.length, row, 32)}
                        title={"title" in item ? item.title : item.clip} data-block={"block" in item ? item.block : undefined}
                        aria-pressed={picked?.id === ("clip" in item ? item.clip : item.block)}
                        onClick={(e) => ("clip" in item ? choose(item.clip, item.at) : (pick({ kind: "music", id: item.block }),
                          player.seek(((e.clientX - e.currentTarget.parentElement!.getBoundingClientRect().left) / px) * view.fps)))}>
                  <Wave sound={item} zoom={px} tone={k === "voice" ? "#9ad7b0" : k === "music" ? "#c9b2f0" : "#8fb3c7"} />
                  {"title" in item && <span>{item.block} {item.title}</span>}
                </button>))}
            </div></div>))}
          <div className="playhead" ref={head} />
        </div>
      </div>
    </section>
  );
}
