import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { SignedOut, follow, getView, sendContext, sendOps, sendUndo, type Change, type Export as Exported, type Picked, type Step, type View } from "./api";
import { Captions, Details, MixPanel } from "./Side";
import { Export } from "./Export";
import { Library } from "./Library";
import { Timeline } from "./Timeline";
import { endOf } from "./cutting";
import { Stage } from "./Stage";
import { clock, t } from "./i18n";
import { Player } from "./player/player";
import { spanAt } from "./player/maths";

declare global { interface Window { studio?: Player } }

export function App() {
  const [view, setView] = useState<View | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const [up, setUp] = useState(true);
  const [picked, setPicked] = useState<Picked | null>(null);
  const [player, setPlayer] = useState<Player | null>(null);
  const playing = useRef<Player | null>(null);
  const [tab, setTab] = useState<"captions" | "footage" | "mix">("captions");
  const [exported, setExported] = useState<Exported | null>(null);
  const [refused, setRefused] = useState<string | null>(null);
  const busy = useRef<"no" | "yes" | "again">("no");

  const makePlayer = useCallback((c: HTMLCanvasElement | null) => {
    if (c) setPlayer(playing.current ??= window.studio = new Player(c));
  }, []);

  const refresh = useCallback(async () => {
    if (busy.current !== "no") { busy.current = "again"; return; }
    do {
      busy.current = "yes";
      try {
        const v = await getView();
        playing.current?.setCut(v);                        // before the page draws it: the timeline asks where the playhead went
        setView(v);
        setProblem(null);
      } catch (e) {
        setProblem(e instanceof SignedOut ? t("signedOut") : t("failed") + (e as Error).message);
      }
    } while ((busy.current as string) === "again");
    busy.current = "no";
  }, []);

  useEffect(() => { void refresh(); return follow(() => void refresh(), setExported, setUp); }, [refresh]);
  useEffect(() => { if (player && view) player.setCut(view); }, [player, view]);
  useEffect(() => { if (view) document.title = `${view.name} · Studio`; }, [view?.name]);

  const attempt = useCallback(async <T,>(work: Promise<T>): Promise<T | false> => {
    try { const got = await work; setRefused(null); return got; } catch (e) {
      setRefused(e instanceof SignedOut ? t("signedOut") : (e as Error).message);
      return false;
    }
  }, []);
  const change = useCallback<Change>(async (ops) => { const got = await attempt(sendOps(ops)); return got && { made: got.step?.made }; }, [attempt]);

  const cut = useMemo(() => (player && view ? cutter(view, player, picked, change, setPicked) : null), [player, view, picked, change]);

  // tell the server where the user is once they rest there
  useEffect(() => {
    if (!player || !view) return;
    let timer: ReturnType<typeof setTimeout>, sent = -1;
    const rest = () => {
      clearTimeout(timer);
      timer = setTimeout(() => { if (!player.playing && player.frame !== sent) { sent = player.frame; sendContext(sent, picked, view.revision).catch(() => {}); } }, 300);
    };
    rest();
    const off = player.subscribe(rest);
    return () => { off(); clearTimeout(timer); };
  }, [player, view?.revision, picked]);

  useEffect(() => {
    if (!player || !view) return;
    const key = (e: KeyboardEvent) => {
      const el = e.target as HTMLElement;
      if (el.closest("input:not([type=range]), textarea, select")) return;
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "z") { e.preventDefault(); void attempt(sendUndo(e.shiftKey ? "redo" : "undo")); return; }
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "b") { e.preventDefault(); cut?.split(); return; }
      if (e.metaKey || e.ctrlKey || e.altKey || (el.closest("input") && e.key !== " ")) return;
      const i = spanAt(view.spans, player.frame), s = view.spans[i];
      const go: Record<string, () => void> = {
        " ": () => player.toggle(),
        ArrowLeft: () => player.seek(player.frame - (e.shiftKey ? view.fps : 1)),
        ArrowRight: () => player.seek(player.frame + (e.shiftKey ? view.fps : 1)),
        ArrowUp: () => player.seek(player.frame > s.f0 ? s.f0 : view.spans[Math.max(0, i - 1)].f0),
        ArrowDown: () => player.seek(view.spans[i + 1]?.f0 ?? view.frames - 1),
        Home: () => player.seek(0),
        End: () => player.seek(view.frames - 1),
        Delete: () => cut?.remove(), Backspace: () => cut?.remove(),
        q: () => cut?.trim("in"), w: () => cut?.trim("out"),
      };
      const k = e.key.length === 1 ? e.key.toLowerCase() : e.key;
      if (go[k] && !(e.repeat && "qwDeleteBackspace".includes(k))) { e.preventDefault(); go[k](); }
    };
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, [player, view, attempt, cut]);

  return (
    <div className="studio">
      <header>
        <strong>{view?.name ?? "Studio"}</strong>
        {view && <span className="quiet">{t("revision", view.revision)} · {clock(view.duration)}{view.lock.picture && ` · ${t("locked")}`}</span>}
        {view && <History step={view.history.undo} redo={view.history.redo} go={(w) => void attempt(sendUndo(w))} />}
        <span className="notes" role="status">
          {problem ?? refused ?? (!up ? t("offline") : view?.fitting ? t("fitting") : view && !view.levels ? t("measuring") : view?.warnings[0] ?? "")}
        </span>
        {view && player && <Export view={view} player={player} last={exported} attempt={attempt} />}
      </header>
      <main>
        <Stage canvas={makePlayer} player={player} view={view} />
        <aside>
          {view && player && <Details view={view} player={player} picked={picked} change={change} />}
          <div className="tabs" role="tablist">
            {(["captions", "footage", "mix"] as const).map((k) => (
              <button key={k} role="tab" aria-selected={tab === k} onClick={() => setTab(k)}>
                {t(k)}{k === "captions" && !!view?.cues.length && <span className="quiet"> {view.cues.length}</span>}
              </button>))}
          </div>
          {tab === "captions" ? <Captions view={view} player={player} change={change} />
            : tab === "footage" ? view && player && <Library view={view} player={player} picked={picked} change={change} pick={setPicked} />
            : view && player && <MixPanel view={view} player={player} change={change} />}
        </aside>
      </main>
      {view && player && <Timeline view={view} player={player} picked={picked} pick={setPicked} change={change} cut={cut} />}
      {!view && !problem && <p className="loading">{t("loading")}</p>}
    </div>
  );
}

export interface Cutter { split(): void; remove(): void; trim(edge: "in" | "out"): void; card(): void }

/** Cuts at the playhead: the picked clip when the playhead is in it, else the main clip there. */
function cutter(view: View, player: Player, picked: Picked | null, change: Change, pick: (p: Picked) => void): Cutter {
  const here = () => {
    const t = player.frame / view.fps, on = view.clips.filter((c) => t >= c.at - 1e-3 && t < endOf(c) - 1e-3);
    return { t, c: on.find((c) => picked?.kind === "clip" && c.id === picked.id) ?? on.find((c) => c.track === "main") };
  };
  return {
    split() { const { t, c } = here(); if (c) void change([{ op: "split_clip", clip: c.id, at: t }]); },
    async card() {
      const got = await change([{ op: "add_card", title: t("newCard"), at: player.frame / view.fps }]);
      if (got && got.made) pick({ kind: "card", id: got.made[0] });
    },
    remove() {
      if (picked?.kind === "card" && view.cards.some((c) => c.id === picked.id)) { void change([{ op: "delete_card", card: picked.id }]); return; }
      if (picked?.kind === "clip" && view.clips.some((c) => c.id === picked.id)) void change([{ op: "delete_clips", clips: [picked.id] }]);
    },
    trim(edge) { const { t, c } = here(); if (c) void change([{ op: "trim_clip", clip: c.id, [edge]: c.in + Math.max(0, t - c.at) * c.speed }]); },
  };
}

/** Who did a step and what it was, in a few words. */
export const stepName = (s: Step) => `${t(s.by === "agent" ? "agent" : "you")}：${s.label ?? [...new Set(s.ops.map((o) => t(`did_${o.op}`)))].join("、")}`;

function History({ step, redo, go }: { step: Step | null; redo: Step | null; go: (w: "undo" | "redo") => void }) {
  const name = stepName;
  return (
    <span className="history">
      <button disabled={!step} onClick={() => go("undo")} title={step ? `${t("undo")} ${name(step)} (⌘Z)` : undefined}>{t("undo")}</button>
      <button disabled={!redo} onClick={() => go("redo")} title={redo ? `${t("redo")} ${name(redo)} (⇧⌘Z)` : undefined}>{t("redo")}</button>
      {step && <span key={step.n} className={`last ${step.by}`}>{name(step)}</span>}
    </span>
  );
}
