/** 验证切线自动镜像 */
import puppeteer from "puppeteer-core";
const EDGE = "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe";
const browser = await puppeteer.launch({ executablePath: EDGE, headless: true, args: ["--no-sandbox"] });
const page = await browser.newPage();
await page.setViewport({ width: 1280, height: 800 });
page.on("pageerror", (e) => console.log("[pageerror]", e.message));
await page.goto("http://localhost:5173/", { waitUntil: "networkidle2" });
await new Promise((r) => setTimeout(r, 800));
await page.evaluate(async () => {
  await window.__edDebug.openPath("D:/Desktop/Workspace/Project/MetroAndroid/app/src/main/assets/map/北京地铁.json");
});
await new Promise((r) => setTimeout(r, 1500));
const out = await page.evaluate(async () => {
  const m = await import("/src/editor/mutate.ts");
  const data = window.__edDebug.store.data;
  const line = data.lines.SD;
  m.setTangent("SD", 0, "东直门", 0.002, -0.001);
  const dir0 = line.direction[0].tangents?.["东直门"];
  const mi = m.findMirrorDir(data, "SD", 0);
  const dir1 = mi >= 0 ? line.direction[mi].tangents?.["东直门"] : "no-mirror";
  m.clearTangent("SD", 0, "东直门");
  const afterClear = {
    d0: line.direction[0].tangents?.["东直门"] ?? null,
    d1: mi >= 0 ? (line.direction[mi].tangents?.["东直门"] ?? null) : "no-mirror",
  };
  return { dir0, mirrorIdx: mi, dir1, afterClear };
});
console.log(JSON.stringify(out));
await browser.close();
