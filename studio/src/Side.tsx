import { useEffect, useRef, useState } from "react";
import type { Clip, View } from "./api";
import { clock, t } from "./i18n";
import type { Player } from "./player/player";

export function Details({ clip }: { clip: Clip | null }) {
  return (
    <section className="details">
      <h2>{t("details")}</h2>
      {!clip ? <p className="quiet">{t("none")}</p> : (
        <>
          <p><b>{clip.id}</b> <span className="quiet">{clip.label} · {clip.scene}</span></p>
          {(clip.text || clip.summary) && <p>{clip.text ? `「${clip.text}」` : clip.summary}</p>}
          <p className="quiet">{t("source")} {clip.in.toFixed(2)}–{clip.out.toFixed(2)} s · {t("length")} {clip.duration.toFixed(2)} s</p>
          {clip.reason && <p className="quiet">{t("why")}：{clip.reason}</p>}
        </>
      )}
    </section>
  );
}

export function Captions({ view, player }: { view: View | null; player: Player | null }) {
  const [now, setNow] = useState<string | null>(null);
  const list = useRef<HTMLOListElement>(null);
  useEffect(() => {
    if (!view || !player) return;
    const show = () => {
      const s = player.frame / view.fps;
      setNow(view.cues.findLast((c) => c.start <= s)?.id ?? null);
    };
    show();
    return player.subscribe(show);
  }, [view, player]);
  useEffect(() => {
    if (!list.current?.matches(":hover")) list.current?.querySelector("[aria-current]")?.scrollIntoView({ block: "nearest" });
  }, [now]);
  return (
    <section className="captions">
      <h2>{t("captions")} {view && view.cues.length > 0 && <span className="quiet">{view.cues.length}</span>}</h2>
      {view && !view.cues.length && <p className="quiet">{t("noCaptions")}</p>}
      <ol ref={list}>
        {view?.cues.map((c) => (
          <li key={c.id}>
            <button aria-current={c.id === now || undefined} onClick={() => player?.seek(Math.ceil(c.start * view.fps))}>
              <time>{clock(c.start)}</time><span>{c.text}</span>{c.low && <i title={t("low")}>?</i>}
            </button>
          </li>
        ))}
      </ol>
    </section>
  );
}
