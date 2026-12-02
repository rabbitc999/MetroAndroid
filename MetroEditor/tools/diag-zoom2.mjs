/** 深挖 zoom.ed 监听器是否注册成功 */
import puppeteer from "puppeteer-core";
const EDGE = "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe";
const browser = await puppeteer.launch({ executablePath: EDGE, headless: true, args: ["--no-sandbox"] });
const page = await browser.newPage();
await page.setViewport({ width: 1280, height: 800 });
const logs = [];
page.on("pageerror", (e) => logs.push(`[pageerror] ${e.message}`));
page.on("console", (m) => logs.push(`[${m.type()}] ${m.text().slice(0, 200)}`));
await page.goto("http://localhost:5173/", { waitUntil: "networkidle2" });
await new Promise((r) => setTimeout(r, 800));
await page.evaluate(async () => {
  await window.__edDebug.openPath("D:/Desktop/Workspace/Project/MetroAndroid/app/src/main/assets/map/北京地铁.json");
});
await new Promise((r) => setTimeout(r, 2200));

const out = await page.evaluate(() => {
  const w = window;
  const svgEl = w.__svg.node();
  const sel = w.d3.select(svgEl);
  const hEd = sel.on("zoom.ed");   // 我们注册的
  const hZoom = sel.on("zoom.zoom"); // d3.zoom 自身的
  // 手动触发 zoom 事件（不走 zoomBehavior）
  let fired = false;
  const orig = sel.on("zoom.ed");
  if (orig) {
    sel.on("zoom.ed", function (ev) { fired = true; orig.call(this, ev); });
  }
  svgEl.dispatchEvent(new Event("zoom"));
  const fired2 = fired;
  // 用 CustomEvent 带 Transform？d3.zoom 的事件对象就是普通 {type:'zoom', transform}
  return {
    edHandler: typeof hEd,
    zoomHandler: typeof hZoom,
    firedAfterDispatch: fired2,
    hasHooks: typeof w.__edHooks,
    hasProj: !!w.__proj,
  };
});
console.log(JSON.stringify(out));
console.log(logs.join("\n"));
await browser.close();
