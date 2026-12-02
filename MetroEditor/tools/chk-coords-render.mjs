/** 四城渲染目检截图：打开 → 开底图 → 全图截图 + 重点新线路段放大截图 */
import puppeteer from "puppeteer-core";

const EDGE = "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe";
const CITIES = ["北京地铁", "上海地铁", "广州地铁", "深圳地铁"];
const OUT = "D:/Desktop/Workspace/Project/MetroAndroid/tools/out/";
const BASE = "D:/Desktop/Workspace/Project/MetroAndroid/app/src/main/assets/map/";

const browser = await puppeteer.launch({ executablePath: EDGE, headless: true, args: ["--no-sandbox"] });
const page = await browser.newPage();
await page.setViewport({ width: 1440, height: 900 });
page.on("pageerror", (e) => console.log(`[pageerror] ${e.message}`));

for (const city of CITIES) {
  await page.goto("http://localhost:5173/", { waitUntil: "networkidle2" });
  await new Promise((r) => setTimeout(r, 800));
  const res = await page.evaluate(async (path) => {
    await window.__edDebug.openPath(path);
  }, BASE + city + ".json");
  await new Promise((r) => setTimeout(r, 2000));
  // 开底图
  await page.evaluate(() => {
    const btn = [...document.querySelectorAll(".topbar button")].find((b) => b.textContent.trim() === "底图");
    if (btn && !btn.classList.contains("basemap-on")) btn.click();
  });
  await new Promise((r) => setTimeout(r, 3500)); // 等瓦片
  const info = await page.evaluate(() => {
    const tiles = document.querySelectorAll("#container svg image").length;
    const z = window.__zoom;
    return {
      tiles,
      zoomType: typeof z,
      hasTransform: z && typeof z.transform === "function",
      hasTransformProp: z && z.transform && typeof z.transform.k === "number",
      proj: typeof window.__proj,
    };
  });
  await page.screenshot({ path: OUT + `chk_${city}_full.png` });
  console.log(`${city}: -> chk_${city}_full.png`);

  // 重点新线路段：按城市给 zoom 中心/级别（先全图后局部）
  const FOCUS = {
    深圳地铁: { c: [114.030, 22.740], k: 12, note: "观澜段SZ22" },   // 观澜一带
    北京地铁: { c: [116.545, 39.985], k: 12, note: "平谷线东段" },   // 通州东
    上海地铁: { c: [121.225, 31.045], k: 12, note: "松江段" },       // 松江新城
    广州地铁: { c: [113.490, 23.180], k: 12, note: "黄埔段" },       // 黄埔长岭居
  };
  const f = FOCUS[city];
  if (f) {
    await page.evaluate((f) => {
      const svg = document.querySelector("#container svg");
      const w = svg.clientWidth, h = svg.clientHeight;
      const x = window.__proj.xScale(f.c[0]);
      const y = window.__proj.yScale(f.c[1]);
      const t = d3.zoomIdentity.translate(w / 2, h / 2).scale(f.k).translate(-x, -y);
      window.__zoom.transform(d3.select(svg), t);
    }, f).catch((e) => console.log("zoom fail:", e.message));
    await new Promise((r) => setTimeout(r, 3000));
    await page.screenshot({ path: OUT + `chk_${city}_focus.png` });
    console.log(`${city}: focus(${f.note}) -> chk_${city}_focus.png`);
  }
}
await browser.close();
