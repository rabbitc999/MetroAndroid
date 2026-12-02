/** 检查 zoom.ed 监听器状态与事件流 */
import puppeteer from "puppeteer-core";
const EDGE = "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe";
const browser = await puppeteer.launch({ executablePath: EDGE, headless: true, args: ["--no-sandbox"] });
const page = await browser.newPage();
await page.setViewport({ width: 1280, height: 800 });
await page.goto("http://localhost:5173/", { waitUntil: "networkidle2" });
await new Promise((r) => setTimeout(r, 800));
await page.evaluate(async () => {
  await window.__edDebug.openPath("D:/Desktop/Workspace/Project/MetroAndroid/app/src/main/assets/map/北京地铁.json");
});
await new Promise((r) => setTimeout(r, 2200));

const out = await page.evaluate(() => {
  const w = window;
  const svgEl = w.__svg.node();
  const listeners = [];
  // getEventListeners 只在 devtools 可用；改用 d3 selection 检查
  const sel = w.d3.select(svgEl);
  const zoomHandler = sel.on("zoom");
  // 用 d3.zoom 触发一次 transform 变化，看 overlay 是否跟随
  const before = w.__svg.select("g").attr("transform");
  // 直接调用 zoomBehavior.transform 触发事件
  const zb = w.__zoom;
  if (zb) {
    zb.transform(w.__svg, w.d3.zoomIdentity.translate(100, 50).scale(1.4309147741770827));
  }
  const after = w.__svg.select("g").attr("transform");
  // overlay 是否移动了
  const c = document.querySelector("#ed-overlay circle");
  const cPos = c ? { cx: +c.getAttribute("cx"), cy: +c.getAttribute("cy") } : null;
  return {
    hasOwnZoomHandler: typeof zoomHandler,
    before, after,
    overlayFirstCircle: cPos,
    overlaySvgExists: !!document.getElementById("ed-overlay"),
    overlayPointerEvents: getComputedStyle(document.getElementById("ed-overlay")).pointerEvents,
  };
});
console.log(JSON.stringify(out, null, 1));
await browser.close();
