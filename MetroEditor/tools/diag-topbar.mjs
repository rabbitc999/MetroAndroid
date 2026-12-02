/** 顶栏布局验证截图 */
import puppeteer from "puppeteer-core";
const EDGE = "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe";
const browser = await puppeteer.launch({ executablePath: EDGE, headless: true, args: ["--no-sandbox"] });
const page = await browser.newPage();
await page.setViewport({ width: 1280, height: 800 });
await page.goto("http://localhost:5173/", { waitUntil: "networkidle2" });
await new Promise((r) => setTimeout(r, 1200));
const layout = await page.evaluate(() => {
  const bar = document.querySelector(".topbar");
  const r = bar?.getBoundingClientRect();
  const kids = [...(bar?.children || [])].slice(0, 6).map((k) => {
    const kr = k.getBoundingClientRect();
    return `${k.textContent.trim().slice(0, 10)}@y${Math.round(kr.y)}`;
  });
  return { rect: r ? `x=${Math.round(r.x)} w=${Math.round(r.width)} h=${Math.round(r.height)}` : null, kids };
});
console.log(JSON.stringify(layout));
await page.screenshot({ path: "D:/Desktop/Workspace/Project/MetroEditor/diag3.png", clip: { x: 0, y: 0, width: 1280, height: 160 } });
await browser.close();
