// Uses the Studio page like a person, in the installed Chrome: node e2e/page.mjs ADDRESS (tests/test_studio_page.py runs it).
import { chromium } from "playwright-core";

const [address] = process.argv.slice(2);
const browser = await chromium.launch({ channel: "chrome", args: ["--autoplay-policy=no-user-gesture-required", "--mute-audio"] });
const failed = [];
const check = (name, ok, more = "") => { console.log(`${ok ? "ok  " : "FAIL"} ${name} ${more}`); if (!ok) failed.push(name); };
try {
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 }, locale: "zh-TW" });
  page.setDefaultTimeout(10000);
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await page.goto(address);
  await page.waitForFunction(() => window.studio?.picture.shown >= 0);
  const view = () => page.evaluate(async () => (await fetch("/api/view")).json());
  const clip = async (id) => (await view()).clips.find((c) => c.id === id);
  const settled = (n) => page.waitForFunction((n) => window.studio.view.revision === n && !document.querySelector("[data-drag]"), n);
  const at = async (sel) => { const b = await page.locator(sel).boundingBox(); return [b.x + b.width / 2, b.y + b.height / 2]; };
  const drag = async (sel, by, hold = 0) => {
    const [x, y] = await at(sel);
    await page.mouse.move(x, y);
    await page.mouse.down();
    await page.mouse.move(x + by / 2, y, { steps: 4 });
    await page.waitForTimeout(hold);
    await page.mouse.move(x + by, y, { steps: 4 });
    await page.mouse.up();
  };
  const colour = () => page.evaluate(() => { const c = document.querySelector("canvas"); return [...c.getContext("2d").getImageData(c.width / 2, c.height / 2, 1, 1).data.slice(0, 3)]; });
  const first = await view(), rev = first.revision, fps = first.fps;

  await page.keyboard.press("Space");
  await page.waitForFunction(() => window.studio.frame > 30);
  await page.keyboard.press("Space");
  const stats = await page.evaluate(() => window.studio.stats);
  check("plays", stats.frames > 20, JSON.stringify(stats));

  // in the second clip (blue), then the first one gets longer: the playhead stays on the same picture
  const c2 = await clip("c002");
  await page.evaluate((f) => window.studio.seek(f), Math.round((c2.at + 1) * fps));
  await page.waitForFunction(() => window.studio.picture.shown === window.studio.frame);
  const [r, , b] = await colour(), frame = await page.evaluate(() => window.studio.frame);
  check("shows the clip under the playhead", b > r + 60);
  await drag("[data-clip=c001] .edge.out", 60);
  await settled(rev + 1);
  const longer = await clip("c001"), next = await clip("c002");
  check("a dragged edge makes the clip longer", longer.duration > 3.2, longer.duration);
  check("what follows moves along", Math.abs(next.at - longer.duration) < 1e-3);
  const moved = await page.evaluate(() => window.studio.frame);
  check("the playhead stays on its picture", moved === frame + Math.round((next.at - c2.at) * fps), `${frame} -> ${moved}`);

  const press = async () => { await page.keyboard.press("Meta+z"); };
  await press();
  await settled(rev);
  check("undo brings the length back", (await clip("c001")).duration === 3);

  await drag("[data-clip=c002]", -640, 600);                // the updates that follow the undo arrive while it is held
  await settled(rev + 2);
  check("a dragged clip changes places", (await view()).clips.filter((c) => c.track === "main").map((c) => c.id).join() === "c002,c001");
  await press();
  await settled(rev);

  await page.locator("[data-cue=k0001] .line").click();
  await page.keyboard.type("改好了");
  await page.keyboard.press("Enter");
  await page.waitForFunction(() => document.querySelector("[data-cue=k0001] .line")?.textContent === "改好了" && window.studio.view.cues[0].text === "改好了");
  check("a typed caption is saved", true);

  await page.locator("[role=tab]").nth(1).click();
  await page.locator("[data-shot^='C'] > button").dragTo(page.locator("[data-clip=c002]"));
  await page.waitForFunction(() => window.studio.view.clips.find((c) => c.id === "c002").media === "C");
  check("a shot dropped on a clip takes its place", (await clip("c002")).duration === c2.duration);
  await press();
  await page.waitForFunction(() => window.studio.view.clips.find((c) => c.id === "c002").media === "B");

  await page.locator(".tools button").last().click();
  await page.locator(".text input").first().fill("七星山");
  await page.keyboard.press("Enter");
  await page.waitForFunction(() => window.studio.view.cards[0]?.title === "七星山");
  check("a place card is added and named", (await view()).cards.length === 1);

  const gate = page.locator("button.export"), sheet = page.locator("dialog");
  await gate.click();                                        // the picture is approved in this project, the captions are not
  await sheet.locator(".go").click();
  await page.waitForFunction(() => window.studio.view.lock.captions);
  check("the user approves the captions", (await view()).changed.length === 0);
  await page.locator("[data-cue=k0001] .line").count() || await page.locator("[role=tab]").first().click();
  await page.locator("[data-cue=k0001] .line").click();
  await page.keyboard.type("又改了");
  await page.keyboard.press("Enter");
  await page.waitForFunction(() => window.studio.view.changed.length === 1);
  await gate.click();
  check("what changed since is listed before an export", (await sheet.locator(".changed li").count()) === 1);
  await page.keyboard.press("Escape");

  console.log("ready");                                      // the test makes an edit from outside now
  await page.waitForFunction(() => document.querySelector(".last.agent")?.textContent.includes("小聲"));
  check("an edit made elsewhere shows up", (await clip("c001")).id === "c001");
  check("no errors on the page", !errors.length, errors.join("; "));
} finally {
  await browser.close();
}
process.exit(failed.length ? 1 : 0);
