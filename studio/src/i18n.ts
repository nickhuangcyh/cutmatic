const zh = {
  play: "播放", pause: "暫停", captions: "字幕", details: "選取的片段", none: "點時間軸上的片段，看它說了什麼、為什麼選它。",
  noCaptions: "還沒有字幕。定剪後會出現在這裡。", offline: "跟 Studio 的連線中斷了，正在重新連接…",
  signedOut: "這個分頁的鑰匙過期了。請重新執行 studio.py open。", loading: "正在讀取剪輯…", measuring: "正在量測音量，聲音大小稍後會更準",
  revision: "第 {n} 版", locked: "已定剪", scenes: "場次", cards: "地點卡", broll: "B-roll", main: "主畫面", voice: "人聲",
  ambience: "環境音", music: "配樂", zoomIn: "放大", zoomOut: "縮小", fit: "全部顯示", source: "素材", length: "長度", low: "辨識信心低",
  why: "選用原因", failed: "讀取剪輯失敗：",
};
const en: typeof zh = {
  play: "Play", pause: "Pause", captions: "Captions", details: "Selected clip", none: "Click a clip on the timeline to see what is said and why it was chosen.",
  noCaptions: "No captions yet. They appear here once the cut is locked.", offline: "Lost the connection to the Studio. Reconnecting…",
  signedOut: "This tab's key has expired. Run studio.py open again.", loading: "Reading the cut…", measuring: "Measuring levels; loudness gets exact in a moment",
  revision: "Version {n}", locked: "Picture locked", scenes: "Scenes", cards: "Cards", broll: "B-roll", main: "Main", voice: "Voice",
  ambience: "Ambience", music: "Music", zoomIn: "Zoom in", zoomOut: "Zoom out", fit: "Show all", source: "Source", length: "Length", low: "Low recognition confidence",
  why: "Why it was chosen", failed: "Could not read the cut: ",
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
