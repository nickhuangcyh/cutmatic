const zh = {
  play: "播放", pause: "暫停", captions: "字幕", details: "選取的片段", none: "點時間軸上的片段，看它說了什麼、為什麼選它。",
  noCaptions: "還沒有字幕。定剪後會出現在這裡。", offline: "跟 Studio 的連線中斷了，正在重新連接…",
  signedOut: "這個分頁的鑰匙過期了。請重新執行 studio.py open。", loading: "正在讀取剪輯…", measuring: "正在量測音量，聲音大小稍後會更準",
  revision: "第 {n} 版", locked: "已定剪", scenes: "場次", cards: "地點卡", broll: "B-roll", main: "主畫面", voice: "人聲",
  ambience: "環境音", music: "配樂", zoomIn: "放大", zoomOut: "縮小", fit: "全部顯示", source: "素材", length: "長度", low: "辨識信心低",
  why: "選用原因", failed: "讀取剪輯失敗：", mix: "混音", musicLevel: "配樂", dip: "講話時再壓低", ambienceLevel: "環境音",
  cleanup: "人聲處理", light: "輕", strong: "強", noCleanup: "不處理", gain: "音量", role: "聲音", asVoice: "人聲", asAmbience: "環境音", asMute: "靜音",
  block: "選取的配樂", undo: "復原", redo: "重做", you: "你", agent: "AI", editTip: "Enter 儲存　/ 拆成兩句　清空就刪除", edit: "修改字幕",
  footage: "素材", searchShots: "搜尋畫面、說過的話、檔名", unused: "沒用過的", noShots: "沒有符合的素材。", usedIn: "用在", poor: "畫質不佳", shotTip: "滑過縮圖可預覽；拖到時間軸可疊上、插入或替換",
  putOver: "疊在播放頭", putAfter: "插到後面", putInstead: "換掉", slip: "取用位置", card: "地點卡", title: "地名", subtitle: "說明", newCard: "地名", addCard: "加地點卡", addCardTip: "在播放頭加一張地點卡",
  cardTip: "拖邊緣改長度", did_replace_clip: "換鏡頭", did_add_clip: "加入鏡頭", did_set_card: "修改地點卡", did_add_card: "加地點卡", did_delete_card: "刪除地點卡",
  split: "切開", splitTip: "在播放頭切開 (⌘B)", remove: "刪除", removeTip: "刪除選取的片段 (Delete)", sourceEnd: "素材到底了", fitting: "正在把配樂重新配到新長度…",
  trimStart: "切掉前面", trimStartTip: "切掉這個片段在播放頭之前的部分 (Q)", trimEnd: "切掉後面", trimEndTip: "切掉這個片段在播放頭之後的部分 (W)",
  dragTip: "拖邊緣可拉長或縮短，拖中間可搬移；按住 Option 不吸附",
  did_trim_clip: "調整片段長度", did_split_clip: "切開片段", did_delete_clips: "刪除片段", did_cut_out: "剪掉一段", did_move_clip: "搬移片段",
  approvePicture: "核准畫面", approveCaptions: "核准字幕", captionsFirst: "還沒有字幕，請 AI 先產生", notYet: "先不要",
  picturePromise: "剪輯定在第 {n} 版，接著做字幕和配樂。之後還是可以小改，輸出前會列給你確認。",
  captionsPromise: "字幕內容確認無誤，接著做配樂和地點卡。之後還是可以改，輸出前會列給你確認。",
  export: "輸出", exporting: "輸出中", exported: "已輸出", final: "完整尺寸", preview: "1080p", previewFor: "比較快，適合先看一遍",
  changedSince: "核准後改過 {n} 處", undone: "已復原", goOn: "輸出的是現在這一版；輸出時可以繼續剪，也可以關掉分頁。",
  startExport: "開始輸出", confirmExport: "確認這些修改並輸出", exportAgain: "再輸出一次", cancel: "取消輸出", cancelled: "已取消輸出。",
  watch: "播放成片", passed: "品質檢查全部通過。", checksFailed: "品質檢查沒過的地方",
  step_captions: "檢查字幕", step_music: "配樂長度", step_cards: "地點卡", step_mix: "混音", step_render: "渲染", step_qc: "品質檢查",
  is_wait: "等待中", is_run: "進行中", is_done: "完成", is_skip: "沒有變動", is_failed: "沒過",
  did_set_mix: "調整混音", did_set_clip_audio: "調整片段聲音", did_set_music_gain: "調整配樂音量", did_set_caption: "修改字幕",
};
const en: typeof zh = {
  play: "Play", pause: "Pause", captions: "Captions", details: "Selected clip", none: "Click a clip on the timeline to see what is said and why it was chosen.",
  noCaptions: "No captions yet. They appear here once the cut is locked.", offline: "Lost the connection to the Studio. Reconnecting…",
  signedOut: "This tab's key has expired. Run studio.py open again.", loading: "Reading the cut…", measuring: "Measuring levels; loudness gets exact in a moment",
  revision: "Version {n}", locked: "Picture locked", scenes: "Scenes", cards: "Cards", broll: "B-roll", main: "Main", voice: "Voice",
  ambience: "Ambience", music: "Music", zoomIn: "Zoom in", zoomOut: "Zoom out", fit: "Show all", source: "Source", length: "Length", low: "Low recognition confidence",
  why: "Why it was chosen", failed: "Could not read the cut: ", mix: "Mix", musicLevel: "Music", dip: "Lower under talking", ambienceLevel: "Natural sound",
  cleanup: "Voice clean-up", light: "Light", strong: "Strong", noCleanup: "None", gain: "Level", role: "Sound", asVoice: "Voice", asAmbience: "Natural", asMute: "Muted",
  block: "Selected music", undo: "Undo", redo: "Redo", you: "You", agent: "AI", editTip: "Enter saves · / splits · empty removes", edit: "Edit caption",
  footage: "Footage", searchShots: "Search what is shown, said, or a file name", unused: "Unused", noShots: "No footage matches.", usedIn: "in", poor: "poor picture", shotTip: "Move over the picture to look through it; drag it to the timeline to lay it over, insert or replace",
  putOver: "Over the picture", putAfter: "Insert after", putInstead: "Replace", slip: "Part used", card: "Place card", title: "Place", subtitle: "Detail", newCard: "Place name", addCard: "Add card", addCardTip: "Add a place card at the playhead",
  cardTip: "drag an edge for its length", did_replace_clip: "other shot", did_add_clip: "added shot", did_set_card: "place card", did_add_card: "added card", did_delete_card: "deleted card",
  split: "Split", splitTip: "Split at the playhead (⌘B)", remove: "Delete", removeTip: "Delete the selected clip (Delete)", sourceEnd: "End of the source", fitting: "Fitting the music to the new length…",
  trimStart: "Trim start", trimStartTip: "Cut away what this clip has before the playhead (Q)", trimEnd: "Trim end", trimEndTip: "Cut away what this clip has after the playhead (W)",
  dragTip: "Drag an edge to make it longer or shorter, the middle to move it; hold Option to turn snapping off",
  did_trim_clip: "clip length", did_split_clip: "split", did_delete_clips: "delete", did_cut_out: "cut out", did_move_clip: "move",
  approvePicture: "Approve the picture", approveCaptions: "Approve the captions", captionsFirst: "No captions yet; ask the AI to make them", notYet: "Not yet",
  picturePromise: "The cut is settled at version {n}; captions and music come next. Small changes stay possible and are listed before the export.",
  captionsPromise: "The caption text is right; music and place cards come next. You can still change it, and changes are listed before the export.",
  export: "Export", exporting: "Exporting", exported: "Exported", final: "Full size", preview: "1080p", previewFor: "faster, for a first look",
  changedSince: "{n} changed since you approved", undone: "undone:", goOn: "This exports the cut as it is now. You can go on editing, or close this tab.",
  startExport: "Export", confirmExport: "Confirm these and export", exportAgain: "Export again", cancel: "Cancel the export", cancelled: "Export cancelled.",
  watch: "Play the video", passed: "All quality checks passed.", checksFailed: "Quality checks that failed",
  step_captions: "Check captions", step_music: "Fit music", step_cards: "Place cards", step_mix: "Mix", step_render: "Render", step_qc: "Quality check",
  is_wait: "waiting", is_run: "working", is_done: "done", is_skip: "unchanged", is_failed: "failed",
  did_set_mix: "mix levels", did_set_clip_audio: "clip sound", did_set_music_gain: "music level", did_set_caption: "caption text",
};
const words = navigator.language.toLowerCase().startsWith("zh") ? zh : en;
document.documentElement.lang = words === zh ? "zh-Hant" : "en";
export const t = (k: keyof typeof zh, n?: string | number) => words[k].replace("{n}", String(n ?? ""));

export function clock(s: number, fps?: number): string {
  const f = fps ? Math.floor((s % 1) * fps + 1e-6) : 0;
  const h = Math.floor(s / 3600), m = Math.floor(s / 60) % 60, q = Math.floor(s % 60);
  const p = (x: number) => String(x).padStart(2, "0");
  return `${h ? `${h}:` : ""}${p(m)}:${p(q)}${fps ? `:${p(f)}` : ""}`;
}
