/** 已提交 waypoint 菱形拖拽同步验证 */
import puppeteer from "puppeteer-core";
const EDGE = "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe";
const browser = await puppeteer.launch({ executablePath: EDGE, headless: true, args: ["--no-sandbox"] });
const page = await browser.newPage();
await page.setViewport({ width: 1280, height: 800 });
page.on("pageerror", (e) => console.log("[pageerror]", e.message));
await page.goto("http://localhost:5173/", { waitUntil: "networkidle2" });
await new Promise((r) => setTimeout(r, 800));
await page.evaluate(async () => {
  await window.__edDebug.openPath("D:/Desktop/Workspace/Project/MetroAndroid/app/src/main/assets/map/北京地铁.json");
});
await new Promise((r) => setTimeout(r, 2200));

const find = await page.evaluate(() => {
  const d = window.__edDebug;
  d.store.sel = { kind: "line", lineId: "SD" };
  window.__edOverlay.rebuild();
  const diamonds = [...document.querySelectorAll("#ed-overlay g:last-of-type rect")].filter(
    (r) => r.getAttribute("transform")?.startsWith("rotate(45")
  );
  const pick = diamonds.find((r) => {
    const x = +r.getAttribute("x") + 4.5;
    return x > 300 && x < 900;
  });
  if (!pick) return null;
  const x = +pick.getAttribute("x") + 4.5, y = +pick.getAttribute("y") + 4.5;
  const at = document.elementFromPoint(x, y);
  return {
    x, y,
    atPoint: at ? { tag: at.tagName, cls: at.getAttribute("class"), fill: at.getAttribute("fill") } : null,
  };
});
if (!find) { console.log("no diamond picked"); process.exit(1); }

// 真实拖拽：down → move 到 +90/+60 → 测量 → up
await page.mouse.move(find.x, find.y);
await page.mouse.down();
for (let i = 1; i <= 10; i++) {
  await page.mouse.move(find.x + 9 * i, find.y + 6 * i);
  await new Promise((r) => setTimeout(r, 15));
}
const during = await page.evaluate(() => {
  const els = [...document.querySelectorAll("#ed-overlay g:last-of-type rect")].filter(
    (r) => r.getAttribute("transform")?.startsWith("rotate(45")
  );
  return els.map((r) => {
    const m = /rotate\(45 ([-\d.]+) ([-\d.]+)\)/.exec(r.getAttribute("transform"));
    return m ? { cx: Math.round(+m[1]), cy: Math.round(+m[2]), fill: r.getAttribute("fill") } : null;
  }).filter(Boolean);
});
await page.mouse.up();
await new Promise((r) => setTimeout(r, 400));

const expected = { cx: find.x + 90, cy: find.y + 60 };
const matched = during.some((p) => p && Math.abs(p.cx - expected.cx) < 2 && Math.abs(p.cy - expected.cy) < 2);
console.log(JSON.stringify({ find, expected, matched, during }, null, 1));
await browser.close();
