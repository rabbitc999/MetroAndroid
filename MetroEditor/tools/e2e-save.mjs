/** E2E：打开→渲染→改数据→保存 diff 预览→确认写入（全部在临时副本上） */
import puppeteer from "puppeteer-core";
import { cpSync, mkdirSync, rmSync } from "fs";

const EDGE = "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe";
const TMP = "C:/Users/rabbitc/AppData/Local/Temp/metro-ed-e2e";
rmSync(TMP, { recursive: true, force: true });
mkdirSync(`${TMP}/map`, { recursive: true });
// 借用真实 assets 做副本（netmap basemap 相对路径 ../ 也能解析）
cpSync("D:/Desktop/Workspace/Project/MetroAndroid/app/src/main/assets/map/深圳地铁.json", `${TMP}/map/深圳地铁.json`);
cpSync("D:/Desktop/Workspace/Project/MetroAndroid/app/src/main/assets/netmap", `${TMP}/netmap`, { recursive: true });

const browser = await puppeteer.launch({ executablePath: EDGE, headless: true, args: ["--no-sandbox"] });
const page = await browser.newPage();
await page.setViewport({ width: 1280, height: 800 });
const logs = [];
page.on("console", (m) => logs.push(`[${m.type()}] ${m.text().slice(0, 160)}`));
page.on("pageerror", (e) => logs.push(`[pageerror] ${e.message}`));

await page.goto("http://localhost:5173/", { waitUntil: "networkidle2" });
await new Promise((r) => setTimeout(r, 800));

// 1. 打开副本
const opened = await page.evaluate(async (p) => {
  const d = window.__edDebug;
  if (!d) return "no __edDebug";
  await d.openPath(p);
  return { file: d.store.fileName, lines: Object.keys(d.store.data.lines).length, baseUrl: d.store.baseUrl };
}, `${TMP}/map/深圳地铁.json`);
logs.push("--- opened: " + JSON.stringify(opened));

// 2. 等渲染 + 检查 SVG
await new Promise((r) => setTimeout(r, 2000));
const svg = await page.evaluate(() => {
  const s = document.querySelector("#container svg");
  return { paths: s?.querySelectorAll("path").length, circles: s?.querySelectorAll("circle").length, images: s?.querySelectorAll("image").length };
});
logs.push("--- svg: " + JSON.stringify(svg));

// 3. 改数据（改名 + 改坐标），触发 dirty
const mutated = await page.evaluate(() => {
  const d = window.__edDebug;
  d.store.data.lines.SZ1.name = "1号线测试改名";
  d.store.data.stations.find((s) => s.name === "机场东").lat += 0.001;
  d.store.dirty = true;
  return d.store.data.lines.SZ1.name;
});
logs.push("--- mutated: " + mutated);

// 4. 保存 → diff 预览
await page.evaluate(() => window.__edDebug.save());
await new Promise((r) => setTimeout(r, 500));
const diffState = await page.evaluate(() => {
  const el = [...document.querySelectorAll(".panel-head")].find((e) => e.textContent.includes("保存预览"));
  const stat = el?.querySelector(".stat")?.textContent?.trim();
  const issues = document.querySelectorAll(".issue").length;
  const hunks = document.querySelectorAll(".hunk").length;
  const confirmBtn = [...document.querySelectorAll("button")].find((b) => b.textContent.includes("确认写入"));
  // dump 前 2 个 hunk 的行
  const hunkTexts = [...document.querySelectorAll(".hunk")].slice(0, 2).map((h) =>
    [...h.querySelectorAll(".dl")].slice(0, 8).map((r) => r.textContent.slice(0, 90))
  );
  return { modalShown: !!el, stat, issues, hunks, canConfirm: !!confirmBtn && !confirmBtn.disabled, hunkTexts };
});
logs.push("--- diff modal: " + JSON.stringify(diffState));

// 5. 确认写入
if (diffState.canConfirm) {
  await page.evaluate(() => window.__edDebug.confirm());
  await new Promise((r) => setTimeout(r, 800));
}

await browser.close();
console.log(logs.join("\n"));
console.log("--- written file check:");
