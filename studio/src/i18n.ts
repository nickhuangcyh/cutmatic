const zh = {
  play: "播放", pause: "暫停", captions: "字幕", details: "選取的片段", none: "點時間軸上的片段，看它說了什麼、為什麼選它。",
  noCaptions: "還沒有字幕。定剪後會出現在這裡。", offline: "跟 Studio 的連線中斷了，正在重新連接…",
  signedOut: "這個分頁的鑰匙過期了。請重新執行 studio.py open。", loading: "正在讀取剪輯…", measuring: "正在量測音量，聲音大小稍後會更準",
  revision: "第 {n} 版", locked: "已定剪", scenes: "場次", cards: "地點卡", broll: "B-roll", main: "主畫面", voice: "人聲",
  ambience: "環境音", music: "配樂", zoomIn: "放大", zoomOut: "縮小", fit: "全部顯示", source: "素材", length: "長度", low: "辨識信心低",
  why: "選用原因", failed: "讀取剪輯失敗：", mix: "混音", musicLevel: "配樂", dip: "講話時再壓低", ambienceLevel: "環境音",
  cleanup: "人聲處理", light: "輕", strong: "強", noCleanup: "不處理", gain: "音量", role: "聲音", asVoice: "人聲", asAmbience: "環境音", asMute: "靜音",
  block: "選取的配樂", undo: "復原", redo: "重做", you: "你", agent: "AI", editTip: "Enter 儲存　/ 拆成兩句　清空就刪除", edit: "修改字幕",
  split: "切開", splitTip: "在播放頭切開 (⌘B)", remove: "刪除", removeTip: "刪除選取的片段 (Delete)", sourceEnd: "素材到底了", fitting: "正在把配樂重新配到新長度…",
  trimStart: "切掉前面", trimStartTip: "切掉這個片段在播放頭之前的部分 (Q)", trimEnd: "切掉後面", trimEndTip: "切掉這個片段在播放頭之後的部分 (W)",
  dragTip: "拖邊緣可拉長或縮短，拖中間可搬移；按住 Option 不吸附",
  did_trim_clip: "調整片段長度", did_split_clip: "切開片段", did_delete_clips: "刪除片段", did_cut_out: "剪掉一段", did_move_clip: "搬移片段",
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
  split: "Split", splitTip: "Split at the playhead (⌘B)", remove: "Delete", removeTip: "Delete the selected clip (Delete)", sourceEnd: "End of the source", fitting: "Fitting the music to the new length…",
  trimStart: "Trim start", trimStartTip: "Cut away what this clip has before the playhead (Q)", trimEnd: "Trim end", trimEndTip: "Cut away what this clip has after the playhead (W)",
  dragTip: "Drag an edge to make it longer or shorter, the middle to move it; hold Option to turn snapping off",
  did_trim_clip: "clip length", did_split_clip: "split", did_delete_clips: "delete", did_cut_out: "cut out", did_move_clip: "move",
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
