/** 临时控制点拖拽同步验证 */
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

const setup = await page.evaluate(() => {
  const d = window.__edDebug;
  d.store.sel = { kind: "line", lineId: "SD" };
  window.__edOverlay.rebuild();
  const pl = [...document.querySelectorAll("#ed-overlay polyline")].filter(
    (p) => p.getAttribute("stroke") === "transparent"
  )[1]; // dir1 的命中线（最上层命中线）
  if (!pl) return null;
  const pts = pl.getAttribute("points").split(" ").map((s) => s.split(",").map(Number));
  // 取一段远离站点/菱形的中点
  return { mid: pts[Math.floor(pts.length / 2)], n: pts.length };
});
if (!setup) { console.log("no hit path"); process.exit(1); }
const mid = setup.mid;

// 真实鼠标事件序列
await page.mouse.move(mid[0], mid[1]);
await page.mouse.down();
const targetX = mid[0] + 120, targetY = mid[1] + 80;
for (let i = 1; i <= 10; i++) {
  await page.mouse.move(mid[0] + 12 * i, mid[1] + 8 * i);
  await new Promise((r) => setTimeout(r, 20));
}
const during = await page.evaluate(() => {
  const el = document.querySelector("#ed-overlay rect[fill='#12B7F5']");
  if (!el) return { tempEl: false };
  return { tempEl: true, x: +el.getAttribute("x") + 5.5, y: +el.getAttribute("y") + 5.5 };
});
await page.mouse.up();
await new Promise((r) => setTimeout(r, 500));
const after = await page.evaluate(() => {
  const d = window.__edDebug;
  const wp = d.store.data.lines.SD.direction[0].waypoints;
  return { wp: wp ? JSON.parse(JSON.stringify(wp)) : null, dirty: d.store.dirty };
});
console.log(JSON.stringify({ mid, expected: { x: targetX, y: targetY }, during, after }, null, 1));
await browser.close();
