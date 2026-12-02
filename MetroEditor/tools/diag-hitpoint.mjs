/** 探查路径命中失败的元素层 */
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

const out = await page.evaluate(async () => {
  const d = window.__edDebug;
  d.store.sel = { kind: "line", lineId: "SD" };
  window.__edOverlay.rebuild();
  await new Promise((r) => setTimeout(r, 100));
  const pls = [...document.querySelectorAll("#ed-overlay polyline")].filter(
    (p) => p.getAttribute("stroke") === "transparent"
  );
  const pl = pls[0];
  const pts = pl.getAttribute("points").split(" ").map((s) => s.split(",").map(Number));
  const mid = pts[Math.floor(pts.length / 2)];
  const el = document.elementFromPoint(mid[0], mid[1]);
  // overlay svg 的 pointer-events
  const svg = document.getElementById("ed-overlay");
  return {
    hitPaths: pls.length,
    mid,
    atPoint: el ? { tag: el.tagName, cls: el.getAttribute("class"), pe: getComputedStyle(el).pointerEvents } : null,
    svgPE: getComputedStyle(svg).pointerEvents,
    svgPos: { x: svg.getBoundingClientRect().x, y: svg.getBoundingClientRect().y },
    plPE: getComputedStyle(pl).pointerEvents,
  };
});
console.log(JSON.stringify(out, null, 1));
await browser.close();
