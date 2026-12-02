/** 验证底图开关挪进顶栏：原生控件隐藏、顶栏按钮点击生效 */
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
await new Promise((r) => setTimeout(r, 2000));

const out = await page.evaluate(() => {
  const native = document.getElementById("map-controls");
  const nativeHidden = native ? getComputedStyle(native).display === "none" : null;
  const btn = [...document.querySelectorAll(".topbar button")].find((b) => b.textContent.trim() === "底图");
  if (!btn) return { nativeHidden, topbarBtn: false };
  const tilesBefore = document.querySelectorAll("#container svg image").length;
  btn.click();
  return new Promise((res) => setTimeout(() => {
    const tilesAfter = document.querySelectorAll("#container svg image").length;
    const aria = document.getElementById("basemap-toggle")?.getAttribute("aria-pressed");
    const btnOn = btn.classList.contains("basemap-on");
    res({ nativeHidden, topbarBtn: true, tilesBefore, tilesAfter, aria, btnOn });
  }, 600));
});
console.log(JSON.stringify(out));
await browser.close();
