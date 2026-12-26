import { useDeferredValue, useEffect, useMemo, useRef, useState } from "react";
import { getLibrary, type Change, type Picked, type Shot, type View } from "./api";
import { endOf } from "./cutting";
import { clock, t } from "./i18n";
import type { Player } from "./player/player";

/** The shot being dragged to the timeline (the browser hides a drag's data until it is dropped). */
export const carried: { shot: Shot | null } = { shot: null };

const plain = (s: string) => s.toLowerCase().replace(/\s+/g, "");

/** Every shot of the footage: search it, look through it, put it in the cut. */
export function Library({ view, player, picked, change, pick }: {
  view: View; player: Player; picked: Picked | null; change: Change; pick: (p: Picked) => void;
}) {
  const [shots, setShots] = useState<Shot[] | null>(null);
  const [text, setText] = useState("");
  const [fresh, setFresh] = useState(false);
  const [chosen, setChosen] = useState<string | null>(null);
  const peeking = useRef(false);
  const words = useDeferredValue(text);
  useEffect(() => { getLibrary(view.media_key).then(setShots, () => setShots([])); }, [view.media_key]);
  useEffect(() => () => { if (peeking.current) player.peek(null); }, [player]);

  const used = useMemo(() => {
    const out = new Map<string, string[]>();
    for (const s of shots ?? []) {
      const ids = view.clips.filter((c) => c.media === s.media && c.in < s.end - 0.05 && c.out > s.start + 0.05).map((c) => c.id);
      if (ids.length) out.set(s.shot, ids);
    }
    return out;
  }, [shots, view.clips]);
  const found = useMemo(() => {
    const q = words.split(/\s+/).map(plain).filter(Boolean);
    return (shots ?? []).filter((s) => {
      const all = plain(`${s.label} ${s.shows} ${s.said} ${s.tags.join(" ")}`);
      return q.every((w) => all.includes(w)) && !(fresh && used.has(s.shot));
    });
  }, [shots, words, fresh, used]);

  const clip = picked?.kind === "clip" ? view.clips.find((c) => c.id === picked.id) : undefined;
  const now = () => player.frame / view.fps;
  const put = async (op: Parameters<Change>[0][number]) => {
    const got = await change([op]);
    if (got && got.made?.[0]) pick({ kind: "clip", id: got.made[0] });
  };
  const insert = (s: Shot) => {
    const main = view.clips.filter((c) => c.track === "main");
    const after = clip?.track === "main" ? clip : main.find((c) => now() < endOf(c));
    void put({ op: "add_clip", shot: s.shot, after: (after ?? main[main.length - 1]).id });
  };
  const peek = (e: React.PointerEvent, s: Shot) => {
    if (player.playing) return;
    const r = e.currentTarget.getBoundingClientRect(), x = Math.min(1, Math.max(0, (e.clientX - r.left) / r.width));
    peeking.current = true;
    player.peek({ media: s.media, t: s.start + x * (s.end - s.start) });
  };
  return (
    <section className="library">
      <div className="search">
        <input type="search" value={text} placeholder={t("searchShots")} aria-label={t("searchShots")} onChange={(e) => setText(e.target.value)} />
        <label><input type="checkbox" checked={fresh} onChange={(e) => setFresh(e.target.checked)} />{t("unused")}</label>
      </div>
      {shots && !found.length && <p className="quiet">{t("noShots")}</p>}
      <ul>
        {found.map((s) => (
          <li key={s.shot} data-shot={s.shot} aria-current={chosen === s.shot || undefined} className={s.usable ? undefined : "poor"}>
            <button draggable title={`${s.label}\n${s.shows}${s.said ? `\n「${s.said}」` : ""}\n\n${t("shotTip")}`}
                    onClick={() => setChosen(chosen === s.shot ? null : s.shot)}
                    onDragStart={(e) => { carried.shot = s; e.dataTransfer.effectAllowed = "copy"; e.dataTransfer.setData("text/plain", s.label); if (peeking.current) { peeking.current = false; player.peek(null); } }}
                    onDragEnd={() => { carried.shot = null; }}>
              <span className="thumb" onPointerMove={(e) => peek(e, s)} onPointerLeave={() => { if (peeking.current) { peeking.current = false; player.peek(null); } }}>
                <img src={`/media/thumb/${encodeURIComponent(s.media)}?t=${((s.best[0] + s.best[1]) / 2).toFixed(1)}`} alt="" loading="lazy" draggable={false} />
                <time>{clock(s.end - s.start)}</time>
              </span>
              <span className="about">
                <b>{s.shows || s.label}</b>
                {s.said && <em>「{s.said}」</em>}
                <small>{s.label}{used.has(s.shot) && ` · ${t("usedIn")} ${used.get(s.shot)!.slice(0, 3).join(", ")}`}{!s.usable && ` · ${t("poor")}`}</small>
              </span>
            </button>
            {chosen === s.shot && (
              <div className="put">
                <button onClick={() => void put({ op: "add_clip", shot: s.shot, at: now() })}>{t("putOver")}</button>
                <button onClick={() => insert(s)}>{t("putAfter")}</button>
                <button disabled={!clip} onClick={() => clip && void change([{ op: "replace_clip", clip: clip.id, shot: s.shot }])}>{t("putInstead")}{clip ? ` ${clip.id}` : ""}</button>
              </div>)}
          </li>))}
      </ul>
    </section>
  );
}
