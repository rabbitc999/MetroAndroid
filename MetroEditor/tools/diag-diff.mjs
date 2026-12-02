/** 浏览器内 round-trip 差异定位 */
import puppeteer from "puppeteer-core";
const EDGE = "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe";
const browser = await puppeteer.launch({ executablePath: EDGE, headless: true, args: ["--no-sandbox"] });
const page = await browser.newPage();
await page.goto("http://localhost:5173/", { waitUntil: "networkidle2" });
await new Promise((r) => setTimeout(r, 800));
const out = await page.evaluate(async () => {
  const d = window.__edDebug;
  await d.openPath("C:/Users/rabbitc/AppData/Local/Temp/metro-ed-e2e/map/深圳地铁.json");
  // 与 e2e-save 相同的两处 mutation
  d.store.data.lines.SZ1.name = "1号线测试改名";
  d.store.data.stations.find((s) => s.name === "机场东").lat += 0.001;
  const before = d.store.rawText;
  const after = JSON.stringify(d.store.data, null, d.store.indent);
  const a = before.split("\n"), b = after.split("\n");
  const diffs = [];
  let count = 0;
  for (let i = 0; i < Math.max(a.length, b.length); i++) {
    if (a[i] !== b[i]) {
      count++;
      if (diffs.length < 8) diffs.push({ line: i + 1, old: a[i]?.slice(0, 100), new: b[i]?.slice(0, 100) });
    }
  }
  return { aLen: a.length, bLen: b.length, diffCount: count, diffs };
});
console.log(JSON.stringify(out, null, 1));
await browser.close();
