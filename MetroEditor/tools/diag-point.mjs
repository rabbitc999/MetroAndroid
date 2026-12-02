/** 查黑色多边形是什么元素 */
import puppeteer from "puppeteer-core";

const EDGE = "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe";
const browser = await puppeteer.launch({ executablePath: EDGE, headless: true, args: ["--no-sandbox"] });
const page = await browser.newPage();
await page.setViewport({ width: 1280, height: 800 });
const logs = [];
page.on("console", (m) => logs.push(`[${m.type()}] ${m.text()}`));
page.on("pageerror", (e) => logs.push(`[pageerror] ${e.message}`));
page.on("response", (resp) => {
  if (resp.status() >= 400) logs.push(`[http ${resp.status()}] ${resp.url().slice(0, 140)}`);
});

await page.goto("http://localhost:5173/", { waitUntil: "networkidle2" });
await new Promise((r) => setTimeout(r, 800));

await page.evaluate(async () => {
  const resp = await fetch("/api/file/open", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ path: "D:/Desktop/Workspace/Project/MetroAndroid/app/src/main/assets/map/深圳地铁.json" }),
  });
  const r = await resp.json();
  const abs = new URL(r.baseUrl, location.href).href;
  window.loadDataFromAndroid(JSON.stringify(JSON.parse(r.content)), "now", abs);
});
await new Promise((r) => setTimeout(r, 2500));

const info = await page.evaluate(() => {
  const out = [];
  // 采样多个疑似黑块位置的元素
  for (const [x, y] of [[150, 250], [400, 200], [900, 250], [200, 500]]) {
    const el = document.elementFromPoint(x, y);
    if (!el) { out.push({ x, y, el: null }); continue; }
    const cs = getComputedStyle(el);
    out.push({
      x, y,
      tag: el.tagName,
      cls: el.getAttribute("class"),
      fill: cs.fill,
      fillOpacity: cs.fillOpacity,
      parentCls: el.parentElement?.getAttribute("class"),
      gpCls: el.parentElement?.parentElement?.getAttribute("class"),
      d: el.tagName === "path" ? (el.getAttribute("d") || "").slice(0, 80) : undefined,
    });
  }
  // 各图层分组统计
  const groups = {};
  document.querySelectorAll("#container svg g").forEach((g) => {
    const cls = g.getAttribute("class") || "(none)";
    groups[cls] = (groups[cls] || 0) + 1;
  });
  return { samples: out, groups };
});
console.log(JSON.stringify(info, null, 1));
console.log(logs.join("\n"));
await page.screenshot({ path: "D:/Desktop/Workspace/Project/MetroEditor/diag2.png" });
await browser.close();
