/** 无头诊断：复现编辑器渲染流程，抓控制台错误 */
import puppeteer from "puppeteer-core";

const EDGE = "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe";
const browser = await puppeteer.launch({ executablePath: EDGE, headless: true, args: ["--no-sandbox"] });
const page = await browser.newPage();
const logs = [];
page.on("console", (m) => logs.push(`[${m.type()}] ${m.text()}`));
page.on("pageerror", (e) => logs.push(`[pageerror] ${e.message}`));

await page.goto("http://localhost:5173/", { waitUntil: "networkidle2" });
await new Promise((r) => setTimeout(r, 1000));

// 模拟 App 打开文件：API 直读 + loadDataFromAndroid（与 mapHost.refreshNow 同逻辑）
const r = await page.evaluate(async () => {
  const resp = await fetch("/api/file/open", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ path: "D:/Desktop/Workspace/Project/MetroAndroid/app/src/main/assets/map/深圳地铁.json" }),
  });
  if (!resp.ok) return { err: await resp.text() };
  return resp.json();
});
logs.push(`--- open: token=${r.token} baseUrl=${r.baseUrl} contentLen=${r.content?.length}`);const render = await page.evaluate((r) => {
  if (typeof window.loadDataFromAndroid !== "function") return "loadDataFromAndroid undefined";
  try {
    // 与 mapHost.refreshNow 同口径：绝对 URL
    const abs = new URL(r.baseUrl, location.href).href;
    window.loadDataFromAndroid(JSON.stringify(JSON.parse(r.content)), "now", abs);
    return "called, absBase=" + abs;
  } catch (e) {
    return "THROWN: " + e.message + "\n" + e.stack;
  }
}, r);
logs.push(`--- loadDataFromAndroid: ${render}`);

await new Promise((res) => setTimeout(res, 2500));
// SVG 状态
const svgInfo = await page.evaluate(() => {
  const c = document.getElementById("container");
  const svg = c?.querySelector("svg");
  const paths = svg ? svg.querySelectorAll("path").length : 0;
  const circles = svg ? svg.querySelectorAll("circle").length : 0;
  const loading = document.getElementById("loading");
  return {
    svgExists: !!svg,
    svgSize: svg ? `${svg.getAttribute("width")}x${svg.getAttribute("height")}` : null,
    paths, circles,
    loadingVisible: loading ? getComputedStyle(loading).display : "no-el",
    loadingText: loading?.textContent || "",
  };
});
logs.push("--- svg: " + JSON.stringify(svgInfo));
// 截图
await page.screenshot({ path: "D:/Desktop/Workspace/Project/MetroEditor/diag.png" });
console.log(logs.join("\n"));
await browser.close();
