/** 探查 gSpecial 内容 */
import puppeteer from "puppeteer-core";
const EDGE = "C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe";
const browser = await puppeteer.launch({ executablePath: EDGE, headless: true, args: ["--no-sandbox"] });
const page = await browser.newPage();
await page.setViewport({ width: 1280, height: 800 });
page.on("pageerror", (e) => console.log("[pageerror]", e.message));
await page.goto("http://localhost:5173/", { waitUntil: "networkidle2" });
await new Promise((r) => setTimeout(r, 800));
await page.evaluate(async () => {
  await window.__edDebug.openPath("D:/Desktop/Workspace/Project/MetroAndroid/app/src/main/assets/map/上海地铁.json");
});
await new Promise((r) => setTimeout(r, 2200));
const out = await page.evaluate(async () => {
  const d = window.__edDebug;
  d.store.sel = { kind: "line", lineId: "S13" };
  const ov = window.__edOverlay;
  if (!ov) return { noHook: true };
  let err = null;
  try {
    ov.rebuild();
  } catch (e) {
    err = e.message;
  }
  await new Promise((r) => setTimeout(r, 100));
  const gs = document.querySelectorAll("#ed-overlay g")[2];
  return {
    selKind: d.store.sel?.kind,
    hasProj: !!window.__proj,
    hasSvg: !!window.__svg?.node(),
    mapPaths: document.querySelectorAll("#container svg path").length,
    gStationsN: document.querySelectorAll("#ed-overlay g")[0]?.children.length,
    gSpecialChildren: gs?.children.length,
    polylines: document.querySelectorAll("#ed-overlay polyline").length,
    lineKeyExists: !!d.store.data?.lines?.S13,
    dirN: d.store.data?.lines?.S13?.direction?.length,
    stN: d.store.data?.lines?.S13?.direction?.[0]?.station?.length,
    stationDictN: d.store.data?.stations?.length,
    firstName: d.store.data?.lines?.S13?.direction?.[0]?.station?.[0]?.name,
    firstInStations: d.store.data?.stations?.some((s) => s.name === d.store.data?.lines?.S13?.direction?.[0]?.station?.[0]?.name),
    err,
  };
});
console.log(JSON.stringify(out));
await browser.close();
