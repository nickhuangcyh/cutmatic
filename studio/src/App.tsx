import { useCallback, useEffect, useRef, useState } from "react";
import { SignedOut, follow, getView, type View } from "./api";
import { Captions, Details } from "./Side";
import { Timeline } from "./Timeline";
import { Stage } from "./Stage";
import { clock, t } from "./i18n";
import { Player } from "./player/player";
import { spanAt } from "./player/maths";

declare global { interface Window { studio?: Player } }

export function App() {
  const [view, setView] = useState<View | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const [up, setUp] = useState(true);
  const [picked, setPicked] = useState<string | null>(null);
  const [player, setPlayer] = useState<Player | null>(null);
  const busy = useRef<"no" | "yes" | "again">("no");

  const makePlayer = useCallback((c: HTMLCanvasElement | null) => {
    if (c) setPlayer((p) => p ?? (window.studio = new Player(c)));
  }, []);

  const refresh = useCallback(async () => {
    if (busy.current !== "no") { busy.current = "again"; return; }
    do {
      busy.current = "yes";
      try {
        setView(await getView());
        setProblem(null);
      } catch (e) {
        setProblem(e instanceof SignedOut ? t("signedOut") : t("failed") + (e as Error).message);
      }
    } while ((busy.current as string) === "again");
    busy.current = "no";
  }, []);

  useEffect(() => { void refresh(); return follow(() => void refresh(), setUp); }, [refresh]);
  useEffect(() => { if (player && view) player.setCut(view); }, [player, view]);
  useEffect(() => { if (view) document.title = `${view.name} · Studio`; }, [view?.name]);

  useEffect(() => {
    if (!player || !view) return;
    const key = (e: KeyboardEvent) => {
      if ((e.target as HTMLElement).closest("input, textarea, [contenteditable]") || e.metaKey || e.ctrlKey || e.altKey) return;
      const i = spanAt(view.spans, player.frame), s = view.spans[i];
      const go: Record<string, () => void> = {
        " ": () => player.toggle(),
        ArrowLeft: () => player.seek(player.frame - (e.shiftKey ? view.fps : 1)),
        ArrowRight: () => player.seek(player.frame + (e.shiftKey ? view.fps : 1)),
        ArrowUp: () => player.seek(player.frame > s.f0 ? s.f0 : view.spans[Math.max(0, i - 1)].f0),
        ArrowDown: () => player.seek(view.spans[i + 1]?.f0 ?? view.frames - 1),
        Home: () => player.seek(0),
        End: () => player.seek(view.frames - 1),
      };
      if (go[e.key]) { e.preventDefault(); go[e.key](); }
    };
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, [player, view]);

  const clip = view?.clips.find((c) => c.id === picked) ?? null;
  return (
    <div className="studio">
      <header>
        <strong>{view?.name ?? "Studio"}</strong>
        {view && <span className="quiet">{t("revision", view.revision)} · {clock(view.duration)}{view.lock.picture && ` · ${t("locked")}`}</span>}
        <span className="notes" role="status">
          {problem ?? (!up ? t("offline") : view && !view.levels ? t("measuring") : view?.warnings[0] ?? "")}
        </span>
      </header>
      <main>
        <Stage canvas={makePlayer} player={player} view={view} />
        <aside>
          <Details clip={clip} />
          <Captions view={view} player={player} />
        </aside>
      </main>
      {view && player && <Timeline view={view} player={player} picked={picked} pick={setPicked} />}
      {!view && !problem && <p className="loading">{t("loading")}</p>}
    </div>
  );
}
