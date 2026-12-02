/** E2E：底部校验条 / 路径点击控制点 / 刷新保留缩放 */
import puppeteer from "puppeteer-core";
const EDGE = "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe";
const browser = await puppeteer.launch({ executablePath: EDGE, headless: true, args: ["--no-sandbox"] });
const page = await browser.newPage();
await page.setViewport({ width: 1280, height: 800 });
const logs = [];
page.on("pageerror", (e) => logs.push(`[pageerror] ${e.message}`));
page.on("console", (m) => { if (m.type() === "error") logs.push(`[error] ${m.text().slice(0, 120)}`); });
await page.goto("http://localhost:5173/", { waitUntil: "networkidle2" });
await new Promise((r) => setTimeout(r, 800));

// 1. 打开上海（副本路径直读真实文件不影响——只读打开）
await page.evaluate(async () => {
  await window.__edDebug.openPath("D:/Desktop/Workspace/Project/MetroAndroid/app/src/main/assets/map/上海地铁.json");
});
await new Promise((r) => setTimeout(r, 2200));

// 2. 底部校验条
const bar = await page.evaluate(() => {
  const el = document.querySelector(".val-bar");
  const head = el?.querySelector(".val-head span")?.textContent;
  return { exists: !!el, summary: head };
});
logs.push("--- valbar: " + JSON.stringify(bar));

// 3. 刷新保留缩放：设一个缩放变换 → 触发 refreshNow → 检查 g transform 不重置
const zoomKept = await page.evaluate(async () => {
  const w = window;
  const d = window.__edDebug;
  // 先缩放平移到某视图
  const t0 = w.d3.zoomIdentity.translate(300, 200).scale(2.5);
  w.__zoom.transform(w.__svg, t0);
  const before = w.__svg.select("g").attr("transform");
  // 触发一次数据变更 + 重绘
  d.store.data.lines.S1.name = d.store.data.lines.S1.name; // no-op touch
  d.store.dirty = true;
  // 直接调用内部 refreshNow（mapHost 不在 debug 钩子里，通过 touch 触发）
  const { scheduleRefresh } = await import("/src/editor/mapHost.ts");
  scheduleRefresh();
  await new Promise((r) => setTimeout(r, 400));
  const after = w.__svg.select("g").attr("transform");
  return { before, after, kept: before === after };
});
logs.push("--- zoomKept: " + JSON.stringify(zoomKept));

// 4. 路径点击 → 临时控制点 → 提交
const wpTest = await page.evaluate(async () => {
  const w = window;
  const d = window.__edDebug;
  d.store.sel = { kind: "line", lineId: "S13" };
  window.__edOverlay.rebuild();
  await new Promise((r) => setTimeout(r, 100));
  const hits = [...document.querySelectorAll("#ed-overlay polyline")].filter(
    (p) => p.getAttribute("stroke") === "transparent"
  );
  if (!hits.length) return { hitPaths: 0 };
  const pl = hits[0];
  const pts = pl.getAttribute("points").split(" ").map((s) => s.split(",").map(Number));
  const mid = pts[Math.floor(pts.length / 2)];
  const before = d.store.data.lines.S13.direction[0].waypoints?.length || 0;
  // pointerdown 在 hit path 上 → move → up
  pl.dispatchEvent(new PointerEvent("pointerdown", {
    bubbles: true, clientX: mid[0] + 3, clientY: mid[1] + 2,
  }));
  await new Promise((r) => setTimeout(r, 60));
  const tempShown = !!document.querySelector("#ed-overlay rect[fill='#12B7F5']");
  window.dispatchEvent(new PointerEvent("pointermove", {
    bubbles: true, clientX: mid[0] + 8, clientY: mid[1] + 5,
  }));
  window.dispatchEvent(new PointerEvent("pointerup", {
    bubbles: true, clientX: mid[0] + 8, clientY: mid[1] + 5,
  }));
  await new Promise((r) => setTimeout(r, 500));
  const after = d.store.data.lines.S13.direction[0].waypoints?.length || 0;
  const afterMirror = d.store.data.lines.S13.direction[1].waypoints?.length || 0;
  const newWp = d.store.data.lines.S13.direction[0].waypoints?.[0];
  return {
    hitPaths: hits.length, tempShown,
    wpBefore: before, wpAfter: after, mirrorWp: afterMirror,
    newWpAfter: newWp?.after, pts: newWp?.points?.length,
  };
});
logs.push("--- wpTest: " + JSON.stringify(wpTest));

console.log(logs.join("\n"));
await browser.close();
