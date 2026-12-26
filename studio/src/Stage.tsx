import { useEffect, useRef, useState } from "react";
import type { Card, View } from "./api";
import { clock, t } from "./i18n";
import type { Player } from "./player/player";

const SOON = 2;   // s before a card shows that its page is loaded

function LiveCard({ card, view, player }: { card: Card; view: View; player: Player }) {
  const ref = useRef<HTMLIFrameElement>(null);
  useEffect(() => {
    const show = () => {
      const f = ref.current;
      if (!f) return;
      const at = player.frame / view.fps - card.at;
      f.style.visibility = at >= 0 && at < card.duration ? "visible" : "hidden";
      (f.contentWindow as (Window & { seekCard?: (ms: number) => void }) | null)?.seekCard?.(Math.max(0, at) * 1000);
    };
    const f = ref.current;
    f?.addEventListener("load", show);
    show();
    const off = player.subscribe(show);
    return () => { off(); f?.removeEventListener("load", show); };
  }, [card, view, player]);
  return <iframe ref={ref} title={card.title} src={`/card/${encodeURIComponent(card.id)}?v=${encodeURIComponent(card.title + card.subtitle + card.duration)}`}
                 tabIndex={-1} style={{ visibility: "hidden" }} />;
}

/** The picture with captions and cards over it, and the transport under it. */
export function Stage({ canvas, player, view }: { canvas: (c: HTMLCanvasElement | null) => void; player: Player | null; view: View | null }) {
  const box = useRef<HTMLDivElement>(null);
  const time = useRef<HTMLTimeElement>(null);
  const [cue, setCue] = useState("");
  const [cards, setCards] = useState<Card[]>([]);
  const [playing, setPlaying] = useState(false);
  const [size, setSize] = useState({ w: 640, h: 360 });
  const ratio = view ? view.width / view.height : 16 / 9;

  useEffect(() => {
    const ro = new ResizeObserver(([e]) => {
      const { width, height } = e.contentRect, w = Math.min(width, height * ratio);
      setSize({ w: Math.floor(w), h: Math.floor(w / ratio) });
    });
    ro.observe(box.current!);
    return () => ro.disconnect();
  }, [ratio]);

  useEffect(() => {
    if (!player || !view) return;
    const show = () => {
      const s = player.frame / view.fps;
      if (time.current) time.current.textContent = clock(s, view.fps);
      setPlaying(player.playing);
      setCue(view.cues.find((c) => c.start <= s && s < c.end)?.text ?? "");
      const near = view.cards.filter((c) => s > c.at - SOON && s < c.at + c.duration + 0.5);
      setCards((old) => (old.length === near.length && old.every((c, i) => c === near[i]) ? old : near));
    };
    show();
    return player.subscribe(show);
  }, [player, view]);

  const w = 1280, h = Math.round(1280 / ratio);
  return (
    <section className="stage">
      <div className="screen" ref={box}>
        <div className="frame" style={{ width: size.w, height: size.h }} onClick={() => player?.toggle()}>
          <canvas ref={canvas} width={w} height={h} />
          <div className="over" style={{ width: w, height: h, transform: `scale(${size.w / w})` }}>
            {view && player && cards.map((c) => c.live
              ? <LiveCard key={c.id} card={c} view={view} player={player} />
              : <div key={c.id} className="plaincard">{c.title}<small>{c.subtitle}</small></div>)}
            {cue && <p className="cue"><span>{cue}</span></p>}
          </div>
        </div>
      </div>
      <div className="transport">
        <button className="play" onClick={() => player?.toggle()} aria-label={playing ? t("pause") : t("play")} disabled={!view}>
          <svg viewBox="0 0 16 16" aria-hidden="true">{playing ? <path d="M3 2h4v12H3zM9 2h4v12H9z" /> : <path d="M3 1.5v13l11-6.5z" />}</svg>
        </button>
        <time ref={time}>00:00:00</time>
        <span className="quiet">/ {view ? clock(view.duration, view.fps) : "–"}</span>
      </div>
    </section>
  );
}
