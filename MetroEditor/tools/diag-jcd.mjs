/** 深圳机场东补站验证：加载 + 校验 + 渲染 */
import puppeteer from "puppeteer-core";
const EDGE = "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe";
const browser = await puppeteer.launch({ executablePath: EDGE, headless: true, args: ["--no-sandbox"] });
const page = await browser.newPage();
await page.setViewport({ width: 1280, height: 800 });
page.on("pageerror", (e) => console.log("[pageerror]", e.message));
await page.goto("http://localhost:5173/", { waitUntil: "networkidle2" });
await new Promise((r) => setTimeout(r, 800));
await page.evaluate(async () => {
  await window.__edDebug.openPath("D:/Desktop/Workspace/Project/MetroAndroid/app/src/main/assets/map/深圳地铁.json");
});
await new Promise((r) => setTimeout(r, 2500));

const out = await page.evaluate(async () => {
  const d = window.__edDebug;
  const l = d.store.data.lines.SZ20;
  const names0 = l.direction[0].station.map((s) => s.name);
  const names1 = l.direction[1].station.map((s) => s.name);
  const v = await import("/src/editor/validate.ts");
  const issues = v.validateData(d.store.data);
  const svg = document.querySelector("#container svg");
  // 机场东站圆是否在 overlay（SD 之类未选线，站手柄层）
  return {
    dir0Has: names0.includes("机场东"),
    dir1Has: names1.includes("机场东"),
    dir0Idx: names0.indexOf("机场东"),
    issues: issues.length,
    errorCount: issues.filter((i) => i.level === "error").length,
    svgPaths: svg?.querySelectorAll("path").length,
    valSummary: document.querySelector(".val-head span")?.textContent,
  };
});
console.log(JSON.stringify(out));
await browser.close();
