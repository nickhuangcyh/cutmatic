import { useEffect, useRef, useState } from "react";
import type { Card, Change, Clip, Mix, Picked, View } from "./api";
import { clock, t } from "./i18n";
import type { Player } from "./player/player";

interface Part { view: View; player: Player; change: Change }

const dB = (x: number) => `${x > 0 ? "+" : x < 0 ? "−" : ""}${Math.abs(Math.round(x * 10) / 10)} dB`;

const SETTLE = 300;   // ms after the last arrow key or release until a level is saved

/** A slider heard while it moves (`live`) and saved when it is let go (`save`). */
function Level({ label, value, min, max, step = 1, live, save, show = dB }: {
  label: string; value: number; min: number; max: number; step?: number; live: (x: number) => void; save: (x: number) => Promise<unknown>; show?: (x: number) => string;
}) {
  const ref = useRef<HTMLInputElement>(null);
  const [now, setNow] = useState(value);
  const doing = useRef({ live, save, value });
  const mine = useRef<number | null>(null);                 // what the user set and the cut does not say yet
  doing.current = { live, save, value };
  useEffect(() => { if (mine.current === null) setNow(value); }, [value]);
  useEffect(() => {
    const el = ref.current!;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const store = async () => {
      clearTimeout(timer);
      timer = undefined;
      const x = mine.current, { save, value, live } = doing.current;
      if (x === null) return;
      const ok = x === value || (await save(x));
      if (mine.current !== x) return;                       // moved again meanwhile: that one counts
      mine.current = null;
      if (!ok) { setNow(doing.current.value); live(doing.current.value); }
    };
    // React's onChange is every move; this is the release, or each arrow key: a few in a row are one step
    const done = () => { mine.current = Number(el.value); clearTimeout(timer); timer = setTimeout(store, SETTLE); };
    el.addEventListener("change", done);
    return () => { el.removeEventListener("change", done); if (timer) void store(); };
  }, []);
  return (
    <label className="level">
      <span>{label}</span>
      <input ref={ref} type="range" min={Math.min(min, value)} max={Math.max(max, value)} step={step} value={now}
             aria-valuetext={show(now)} onChange={(e) => { const x = Number(e.target.value); mine.current = x; setNow(x); live(x); }} />
      <output>{show(now)}</output>
    </label>
  );
}

function Choice<T extends string>({ label, value, options, pick }: { label: string; value: T; options: [T, string][]; pick: (v: T) => void }) {
  return (
    <label className="level">
      <span>{label}</span>
      <select value={value} onChange={(e) => pick(e.target.value as T)}>{options.map(([v, name]) => <option key={v} value={v}>{name}</option>)}</select>
    </label>
  );
}

/** Another part of the same source in the same place, seen while it moves. */
function Slip({ clip, player, change }: { clip: Clip; player: Player; change: Change }) {
  const long = clip.out - clip.in, top = clip.media_duration ?? 0;
  if (top - long < 0.1) return null;
  return <Level key={`${clip.id} ${clip.in} ${clip.out}`} label={t("slip")} value={clip.in} min={0} max={Math.max(clip.in, top - long)} step={0.05}
                show={(x) => clock(x, 10).replace(/:(\d)$/, ".$1")} live={(x) => player.peek({ media: clip.media, t: x })}
                save={async (x) => { const ok = await change([{ op: "trim_clip", clip: clip.id, in: x, out: x + long }]); player.peek(null); return ok; }} />;
}

function CardEditor({ card, change }: { card: Card; change: Change }) {
  const field = (key: "title" | "subtitle") => (
    <label className="level text">
      <span>{t(key)}</span>
      <input key={card[key]} defaultValue={card[key]} maxLength={key === "title" ? 60 : 80}
             onFocus={(e) => { if (card[key] === t("newCard")) e.target.select(); }}
             onBlur={async (e) => {
               const el = e.target, x = el.value.trim();
               if (x !== card[key] && !(await change([{ op: "set_card", card: card.id, [key]: x }]))) el.value = card[key];
             }}
             onKeyDown={(e) => {
               if (e.nativeEvent.isComposing || e.keyCode === 229) return;
               if (e.key === "Escape") e.currentTarget.value = card[key];
               if (e.key === "Enter" || e.key === "Escape") e.currentTarget.blur();
             }} />
    </label>
  );
  return <>{field("title")}{field("subtitle")}<p className="quiet">{clock(card.at)}–{clock(card.at + card.duration)} · {t("cardTip")}</p></>;
}

export function Details({ view, player, picked, change }: Part & { picked: Picked | null }) {
  const clip = picked?.kind === "clip" ? view.clips.find((c) => c.id === picked.id) : undefined;
  const block = picked?.kind === "music" ? view.music.find((m) => m.block === picked.id) : undefined;
  const card = picked?.kind === "card" ? view.cards.find((c) => c.id === picked.id) : undefined;
  const sound = clip && view.sounds.find((s) => s.clip === clip.id);
  return (
    <section className="details">
      <h2>{t(block ? "block" : card ? "card" : "details")}</h2>
      {card && <CardEditor key={card.id} card={card} change={change} />}
      {!clip && !block && !card && <p className="quiet">{t("none")}</p>}
      {block && picked && (
        <>
          <p><b>{block.block}</b> {block.title}</p>
          <p className="quiet">{clock(block.at)}–{clock(block.at + block.length)}</p>
          <Level key={block.block} label={t("gain")} value={block.gain_db} min={-24} max={12} live={(x) => player.sound.nudge(picked, x - block.gain_db)}
                 save={(x) => change([{ op: "set_music_gain", block: block.block, gain_db: x }])} />
        </>
      )}
      {clip && picked && (
        <>
          <p><b>{clip.id}</b> <span className="quiet">{clip.label} · {clip.scene}</span></p>
          {(clip.text || clip.summary) && <p>{clip.text ? `「${clip.text}」` : clip.summary}</p>}
          <p className="quiet">{t("source")} {clip.in.toFixed(2)}–{clip.out.toFixed(2)} s · {t("length")} {clip.duration.toFixed(2)} s</p>
          {clip.reason && <p className="quiet">{t("why")}：{clip.reason}</p>}
          <Slip clip={clip} player={player} change={change} />
          {sound && <Level key={clip.id} label={t("gain")} value={sound.clip_gain_db} min={-24} max={24} live={(x) => player.sound.nudge(picked, x - sound.clip_gain_db)}
                           save={(x) => change([{ op: "set_clip_audio", clip: clip.id, gain_db: x }])} />}
          {clip.has_sound && <Choice label={t("role")} value={clip.role} options={[["voice", t("asVoice")], ["ambience", t("asAmbience")], ["mute", t("asMute")]]}
                                     pick={(role) => void change([{ op: "set_clip_audio", clip: clip.id, role }])} />}
        </>
      )}
    </section>
  );
}

/** Levels of the whole video. Music is one level plus how much further it goes down under talking. */
export function MixPanel({ view, player, change }: Part) {
  const m = view.mix, dip = m.duck - m.music_up, trying = useRef<Mix>(m);
  trying.current = m;
  const hear = (part: Partial<Mix>) => player.sound.tryMix({ ...trying.current, ...part });
  const low = (x: number) => Math.min(60, Math.max(0, x));
  return (
    <section className="mix">
      {view.music.length > 0 && <>
        <Level label={t("musicLevel")} value={-m.music_up} min={-30} max={0} live={(x) => hear({ music_up: -x, duck: low(dip - x) })}
               save={(x) => change([{ op: "set_mix", music_up_db: -x, duck_db: low(dip - x) }])} />
        <Level label={t("dip")} value={-dip} min={-30} max={0} live={(x) => hear({ duck: low(m.music_up - x) })}
               save={(x) => change([{ op: "set_mix", duck_db: low(m.music_up - x) }])} />
      </>}
      <Level label={t("ambienceLevel")} value={-m.ambience} min={-40} max={0} live={(x) => hear({ ambience: -x })}
             save={(x) => change([{ op: "set_mix", ambience_db: -x }])} />
      <Choice label={t("cleanup")} value={m.voice} options={[["light", t("light")], ["strong", t("strong")], ["none", t("noCleanup")]]}
              pick={(voice) => void change([{ op: "set_mix", voice }])} />
    </section>
  );
}

function LineEditor({ text, done }: { text: string; done: (text: string | null) => void }) {
  const ref = useRef<HTMLInputElement>(null);
  const over = useRef(false);
  const end = (x: string | null) => { if (!over.current) { over.current = true; done(x); } };
  useEffect(() => { ref.current?.focus(); ref.current?.select(); ref.current?.closest("li")?.scrollIntoView({ block: "nearest" }); }, []);
  return (
    <span className="editor">
      <input ref={ref} defaultValue={text} aria-label={t("edit")} maxLength={400} onBlur={(e) => end(e.target.value)}
             onKeyDown={(e) => {
               if (e.nativeEvent.isComposing || e.keyCode === 229) return;     // Enter that picks a word in a Chinese input method
               if (e.key === "Enter") end(e.currentTarget.value);
               if (e.key === "Escape") end(null);
             }} />
      <small>{t("editTip")}</small>
    </span>
  );
}

export function Captions({ view, player, change }: { view: View | null; player: Player | null; change: Change }) {
  const [now, setNow] = useState<string | null>(null);
  const [editing, setEditing] = useState<string | null>(null);
  const [saving, setSaving] = useState<Record<string, string>>({});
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
  useEffect(() => setSaving({}), [view]);
  useEffect(() => {
    if (!list.current?.matches(":hover, :has(input)")) list.current?.querySelector("[aria-current]")?.scrollIntoView({ block: "nearest" });
  }, [now]);
  const save = async (id: string, old: string, text: string | null) => {
    setEditing(null);
    if (text === null || text.trim() === old) return;
    setSaving((s) => ({ ...s, [id]: text.trim() }));
    if (!(await change([{ op: "set_caption", id, text }]))) setSaving(({ [id]: _, ...rest }) => rest);
  };
  return (
    <section className="captions">
      {view && !view.cues.length && <p className="quiet">{t("noCaptions")}</p>}
      <ol ref={list}>
        {view?.cues.map((c) => {
          const go = () => player?.seek(Math.ceil(c.start * view.fps));
          return (
            <li key={c.id} data-cue={c.id} aria-current={c.id === now || undefined}>
              <button className="when" onClick={go}><time>{clock(c.start)}</time></button>
              {editing === c.id ? <LineEditor text={c.text} done={(x) => void save(c.id, c.text, x)} /> : (
                <button className="line" title={t("edit")} onClick={() => { player?.pause(); go(); setEditing(c.id); }}>{saving[c.id] ?? c.text}</button>
              )}
              {c.low && <i title={t("low")}>?</i>}
            </li>
          );
        })}
      </ol>
    </section>
  );
}
