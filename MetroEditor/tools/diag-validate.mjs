/** 查看上海数据的完整校验信息 */
import puppeteer from "puppeteer-core";
const EDGE = "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe";
const browser = await puppeteer.launch({ executablePath: EDGE, headless: true, args: ["--no-sandbox"] });
const page = await browser.newPage();
await page.setViewport({ width: 1280, height: 800 });
await page.goto("http://localhost:5173/", { waitUntil: "networkidle2" });
await new Promise((r) => setTimeout(r, 800));
const out = await page.evaluate(async () => {
  const d = window.__edDebug;
  await d.openPath("D:/Desktop/Workspace/Project/MetroAndroid/app/src/main/assets/map/上海地铁.json");
  const v = await import("/src/editor/validate.ts");
  return v.validateData(d.store.data);
});
console.log(JSON.stringify(out, null, 1));
await browser.close();
