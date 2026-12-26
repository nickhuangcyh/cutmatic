import { useRef, useState } from "react";
import { cancelExport, sendApproval, startExport, type Export as Exported, type View } from "./api";
import { stepName } from "./App";
import { clock, t } from "./i18n";
import type { Player } from "./player/player";

/** The next thing only the user can say yes to: the picture, the captions, then the export. */
export function Export({ view, player, last, attempt }: {
  view: View; player: Player; last: Exported | null; attempt: <T>(work: Promise<T>) => Promise<T | false>;
}) {
  const box = useRef<HTMLDialogElement>(null);
  const [kind, setKind] = useState<Exported["kind"]>("final");
  const [again, setAgain] = useState(false);                 // the last result was read; show the form
  const gate = !view.lock.picture ? "picture" : !view.lock.captions ? "captions" : null;
  const busy = last?.state === "running";
  const fresh = last?.state === "done" && last.revision === view.revision && last.step === (view.history.undo?.n ?? null);
  const result = last && (busy || !again) ? last : null;
  const now = last?.steps.find((s) => s.state === "run");
  const open = () => { setAgain(!busy && !fresh); box.current?.showModal(); };
  const label = gate ? t(gate === "picture" ? "approvePicture" : "approveCaptions")
    : busy ? `${t("exporting")} ${now ? t(`step_${now.id}`) : ""}${now?.of ? ` ${Math.round(100 * now.done! / now.of)}%` : ""}` : fresh ? t("exported") : t("export");
  const seek = (s: number) => { player.seek(Math.round(s * view.fps)); box.current?.close(); };

  return (
    <>
      <button className={`export${fresh || busy ? "" : " go"}`} disabled={gate === "captions" && !view.cues.length}
        title={gate === "captions" && !view.cues.length ? t("captionsFirst") : undefined} onClick={open}>{label}</button>
      <dialog ref={box} aria-labelledby="export-title" onClick={(e) => { if (e.target === box.current) box.current.close(); }}>
        <div className="sheet">
          <h2 id="export-title">{gate ? label : t("export")}</h2>
          {gate ? (
            <>
              <p>{t(gate === "picture" ? "picturePromise" : "captionsPromise", view.revision)}</p>
              <p className="acts">
                <button onClick={() => box.current?.close()}>{t("notYet")}</button>
                <button className="go" onClick={() => { void attempt(sendApproval([gate], view.revision)); box.current?.close(); }}>{label}</button>
              </p>
            </>
          ) : result ? <Result {...{ view, result, busy, seek, attempt }} next={() => setAgain(true)} /> : (
            <>
              <fieldset>
                {(["final", "preview"] as const).map((k) => (
                  <label key={k}><input type="radio" name="size" checked={kind === k} onChange={() => setKind(k)} />
                    {t(k)} <span className="quiet">{k === "final" ? `${view.width}×${view.height}` : t("previewFor")}</span></label>))}
              </fieldset>
              {view.changed.length > 0 && (
                <section className="changed">
                  <h3>{t("changedSince", view.changed.length)}</h3>
                  <ul>{view.changed.map((s) => <li key={s.n}>{s.undone && `${t("undone")}　`}{stepName(s)}</li>)}</ul>
                </section>)}
              <p className="quiet">{t("goOn")}</p>
              <p className="acts">
                <button onClick={() => box.current?.close()}>{t("notYet")}</button>
                <button className="go" onClick={async () => { if (await attempt(startExport(kind, true)) === false) box.current?.close(); else setAgain(false); }}>
                  {t(view.changed.length ? "confirmExport" : "startExport")}</button>
              </p>
            </>)}
        </div>
      </dialog>
    </>
  );
}

function Result({ view, result, busy, seek, attempt, next }: {
  view: View; result: Exported; busy: boolean; seek: (s: number) => void; attempt: <T>(work: Promise<T>) => Promise<T | false>; next: () => void;
}) {
  const failed = result.report?.failed ?? [];
  return (
    <>
      <ol className="steps">
        {result.steps.map((s) => (
          <li key={s.id} data-state={s.state}>
            <span>{t(`step_${s.id}`)}</span>
            {s.state === "run" && s.of ? <progress value={s.done} max={s.of} /> : <span className="quiet">{t(`is_${s.state}`)}</span>}
          </li>))}
      </ol>
      {result.state === "failed" && <p className="bad">{result.error}</p>}
      {result.state === "cancelled" && <p>{t("cancelled")}</p>}
      {result.state === "done" && <p><a href="/export" target="_blank" rel="noreferrer">{t("watch")}</a> <code>{result.file}</code></p>}
      {result.state === "done" && result.report?.passed && <p>{t("passed")}</p>}
      {failed.length > 0 && (
        <section className="bad">
          <h3>{t("checksFailed")}</h3>
          <ul>{failed.map((c) => <li key={c.id}>{c.details || c.id}
            {result.revision === view.revision && c.at.map((s) => <button key={s} onClick={() => seek(s)}>{clock(s)}</button>)}</li>)}</ul>
        </section>)}
      {!!result.warnings?.length && <ul className="quiet">{result.warnings.map((w) => <li key={w}>{w}</li>)}</ul>}
      {busy && <p className="quiet">{t("goOn")}</p>}
      <p className="acts">
        {busy ? <button onClick={() => void attempt(cancelExport())}>{t("cancel")}</button> : <button onClick={next}>{t("exportAgain")}</button>}
      </p>
    </>
  );
}
