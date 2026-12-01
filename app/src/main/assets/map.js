// ============================================================
//  关掉浏览器默认的长按行为
// ============================================================
// 长按 <button>（＋ / − / 底图）或底图 <image> 时，Chromium 默认会进入
// 「文字选择 / 元素拖拽」这套原生手势：btn 的文字会被拎起来「拖到浏览器」，
// 瓦片也一样。CSS 的 user-select / -webkit-user-drag 已经关了一遍，
// 这里在事件层再兜一道，防止个别 WebView 版本仍按默认行为处理。
['contextmenu', 'dragstart', 'selectstart'].forEach(type => {
    document.addEventListener(type, e => e.preventDefault(), { passive: false });
});

// ============================================================
//  工具函数（排序 & 亮度）
// ============================================================
function extractPrefix(name) {
    const match = name.match(/^\D*/);
    return match ? match[0] : '';
}

function extractLineNumber(name) {
    const match = name.match(/\d+/);
    return match ? parseInt(match[0], 10) : -1;
}

function compareLineName(nameA, nameB) {
    const prefixA = extractPrefix(nameA);
    const prefixB = extractPrefix(nameB);
    const emptyA = prefixA === '';
    const emptyB = prefixB === '';
    if (emptyA !== emptyB) {
        return emptyA ? -1 : 1;
    }
    if (prefixA !== prefixB) {
        return prefixA.localeCompare(prefixB);
    }
    const numA = extractLineNumber(nameA);
    const numB = extractLineNumber(nameB);
    if (numA !== numB) {
        return numA - numB;
    }
    return nameA.localeCompare(nameB);
}

function getContrastTextColor(hexColor) {
    let r, g, b;
    if (hexColor.startsWith('#')) {
        let c = hexColor.substring(1);
        if (c.length === 3) {
            c = c[0] + c[0] + c[1] + c[1] + c[2] + c[2];
        }
        r = parseInt(c.substring(0, 2), 16);
        g = parseInt(c.substring(2, 4), 16);
        b = parseInt(c.substring(4, 6), 16);
    } else {
        return '#000';
    }
    const luminance = 0.299 * r + 0.587 * g + 0.114 * b;
    return luminance > 160 ? '#000' : '#fff';
}

// ============================================================
//  平滑曲线（Catmull-Rom 样条）
// ============================================================
function generateSmoothPoints(points, closed, segmentsPerSegment) {
    // 对每个原始折点补齐邻接控制点，再按 Catmull-Rom 公式插值生成平滑折线。
    if (!points || points.length < 2) return points.slice();
    const pts = points.map(p => (Array.isArray(p) ? { x: p[0], y: p[1] } : p));
    if (pts.length === 2) {
        return pts.map(p => [p.x, p.y]);
    }
    let workPts = pts.slice();
    if (closed) {
        const first = workPts[0];
        const last = workPts[workPts.length - 1];
        if (first.x !== last.x || first.y !== last.y) {
            workPts.push(first);
        }
    }
    if (workPts.length < 4) {
        return workPts.map(p => [p.x, p.y]);
    }
    let expanded = [];
    if (closed) {
        const n = workPts.length;
        expanded.push(workPts[n - 1]);
        expanded.push(...workPts);
        expanded.push(workPts[0]);
    } else {
        const first = workPts[0];
        const second = workPts[1];
        const last = workPts[workPts.length - 1];
        const prevLast = workPts[workPts.length - 2];
        expanded.push({
            x: first.x - (second.x - first.x),
            y: first.y - (second.y - first.y)
        });
        expanded.push(...workPts);
        expanded.push({
            x: last.x + (last.x - prevLast.x),
            y: last.y + (last.y - prevLast.y)
        });
    }
    const result = [];
    const seg = segmentsPerSegment || 10;
    for (let i = 0; i < expanded.length - 3; i++) {
        const p0 = expanded[i];
        const p1 = expanded[i + 1];
        const p2 = expanded[i + 2];
        const p3 = expanded[i + 3];
        for (let j = 0; j < seg; j++) {
            const t = j / seg;
            const t2 = t * t;
            const t3 = t2 * t;
            const x = 0.5 * ((2 * p1.x) +
                (-p0.x + p2.x) * t +
                (2 * p0.x - 5 * p1.x + 4 * p2.x - p3.x) * t2 +
                (-p0.x + 3 * p1.x - 3 * p2.x + p3.x) * t3);
            const y = 0.5 * ((2 * p1.y) +
                (-p0.y + p2.y) * t +
                (2 * p0.y - 5 * p1.y + 4 * p2.y - p3.y) * t2 +
                (-p0.y + 3 * p1.y - 3 * p2.y + p3.y) * t3);
            result.push([x, y]);
        }
    }
    return result;
}

// ============================================================
//  全局状态
// ============================================================
let metroData = null;
const LABEL_BASE_SIZE = 2;

/**
 * 站名字号基准（地图坐标单位）。
 *
 * 屏幕上看到的字号 = 本值 × 缩放倍率 k，而标签随线网一起被 d3 缩放，
 * 所以代码里用 LABEL_BASE_SIZE / k 抵消，让字号在屏幕上恒定。
 * 历史模式的倍率是「整张网的点缀」：k 通常在 1~2 之间，抵消后屏幕上只剩 2px，
 * 站名糊成一片（2026 那档 k≈1 时看着正常，1969 那档 k=1.7 就只有一半大小）。
 * 所以历史模式把基准翻倍。
 */
function labelBaseSize() {
    // 档位越早期站点越少，字就能放大；线网铺满屏的时候放大只会互相压字
    return LABEL_BASE_SIZE * historyLabelScale();
}

function labelMaxSize() {
    return LABEL_BASE_SIZE * 2 * historyLabelScale();
}

/**
 * 历史模式下把互相压字的站名整条藏掉（换乘站优先保留）。
 *
 * 只在历史模式做：正常线网视图的站名密度是渲染调好的，动它会改变既有观感。
 * 比较直接用 getBBox 的局部坐标——所有标签同一个字号、同一个缩放，局部坐标
 * 的重叠关系等价于屏幕上的重叠关系，不用再乘一次 k。
 */
function historyDeclutterLabels() {
    if (!historyMode || !stationLabels) return;
    const items = [];
    stationLabels.each(function (d) {
        const box = this.getBBox();
        items.push({ el: this, box, pri: d && d.isTransfer ? 0 : 1 });
    });
    // 换乘站优先占位；同优先级按横坐标排，保证每次渲染结果一致
    items.sort((a, b) => (a.pri - b.pri) || (a.box.x - b.box.x));
    const kept = [];
    const pad = 0.35;
    for (const it of items) {
        const b = it.box;
        let clash = false;
        for (let i = 0; i < kept.length; i++) {
            const k = kept[i];
            if (b.x < k.x + k.width + pad && b.x + b.width + pad > k.x &&
                b.y < k.y + k.height + pad && b.y + b.height + pad > k.y) {
                clash = true;
                break;
            }
        }
        it.el.style.display = clash ? 'none' : null;
        if (!clash) kept.push(b);
    }
}

/** 生长动画结束后把 dash 清干净，否则以后改线型（虚线）会被这段 dash 吃掉。 */
function resetDash(node) {
    d3.select(node).attr("stroke-dasharray", null).attr("stroke-dashoffset", null);
}

/** 历史模式下站名字号的放大倍数：稀疏档位 2 倍，密集档位维持原样。 */
function historyLabelScale() {
    if (!historyMode) return 1;
    const n = stationData ? stationData.length : 0;
    if (n <= 30) return 2;
    if (n <= 90) return 1.5;
    return 1;
}
let globalBounds = null;
let currentZoomK = 1;
let currentMode = 'all'; // 'all' | 'highlight' | 'route'
let currentHighlightGroupKey = 'all';
let routeStationNames = [];

// 用于存储渲染上下文
let svg, g, pathGroup, stationGroup, tempLineGroup;
let pathElements, stationCircles, stationLabels;
let platformCircles, expressStopCircles, routingCircles;
let zoomBehavior;
let stationData = [];
let rawDirections = [];
let mergedLines = [];
let dirKeyToGroupKey = new Map();

// 经纬度 → 地图坐标的线性投影，底图图层要复用它（这样瓦片和线网天然对齐）
let mapXScale = null;
let mapYScale = null;
let mapInnerSize = 0;
/** 当前地图是否带底图；决定「默认视角」和「看全图」用 cover 还是 contain。 */
let mapHasBasemap = false;

// ============================================================
//  底图图层（离线瓦片，方案见 doc/08）
// ============================================================
// 底图不是重绘出来的，而是一堆 <image> 放在线网下面、跟着同一个 zoom 变换走。
// 缩放停下后再按当前倍率重算瓦片层级，既能保持清晰，也不用每帧重建。
let basemapCfg = null;       // 由 JSON 的 basemap 字段解析而来
let basemapLayer = null;     // <g class="basemap">
let basemapTiles = new Map();// "z/x/y" → <image>，按需复用，避免重复加载
let basemapWanted = true;    // 用户开关
let basemapTimer = 0;
// 当前地图 JSON 的地址（Android 注入时传入）。basemap.dir 是相对它的路径，
// 所以 JSON 提到哪一层、底图目录跟着走就行。
let mapBaseUrl = document.baseURI;

/**
 * WGS-84 → GCJ-02。
 *
 * 高德瓦片是 GCJ 坐标，不校正会整体偏 500 m 左右。
 *
 * **多项式入参必须先平移到「中国参考点 (105°E, 35°N)」附近**：`0.1 * x * x` 这一项
 * 如果直接喂 113 这样的绝对经度，会变成 1200 多的巨值，算出来的偏移比真实值大 3 倍
 * （北京 2.0 km / 广州 1.2 km），底图在屏幕上就是整体歪掉的。
 */
function basemapWgs2Gcj(lng, lat) {
    const a = 6378245.0, ee = 0.00669342162296594323;
    const outOfChina = lng < 72.004 || lng > 137.8347 || lat < 0.8293 || lat > 55.8271;
    if (outOfChina) return { lng: lng, lat: lat };
    const x = lng - 105.0;
    const y = lat - 35.0;
    const radLat = lat / 180.0 * Math.PI;
    let magic = Math.sin(radLat);
    magic = 1 - ee * magic * magic;
    const sqrtMagic = Math.sqrt(magic);
    let dLat0 = -100.0 + 2.0 * x + 3.0 * y + 0.2 * y * y + 0.1 * x * y + 0.2 * Math.sqrt(Math.abs(x)) +
        (20.0 * Math.sin(6.0 * x * Math.PI) + 20.0 * Math.sin(2.0 * x * Math.PI)) * 2.0 / 3.0 +
        (20.0 * Math.sin(y * Math.PI) + 40.0 * Math.sin(y / 3.0 * Math.PI)) * 2.0 / 3.0 +
        (160.0 * Math.sin(y / 12.0 * Math.PI) + 320 * Math.sin(y * Math.PI / 30.0)) * 2.0 / 3.0;
    let dLng0 = 300.0 + x + 2.0 * y + 0.1 * x * x + 0.1 * x * y + 0.1 * Math.sqrt(Math.abs(x)) +
        (20.0 * Math.sin(6.0 * x * Math.PI) + 20.0 * Math.sin(2.0 * x * Math.PI)) * 2.0 / 3.0 +
        (20.0 * Math.sin(x * Math.PI) + 40.0 * Math.sin(x / 3.0 * Math.PI)) * 2.0 / 3.0 +
        (150.0 * Math.sin(x / 12.0 * Math.PI) + 300.0 * Math.sin(x / 30.0 * Math.PI)) * 2.0 / 3.0;
    const dLat = (dLat0 * 180.0) / ((a * (1 - ee)) / (magic * sqrtMagic) * Math.PI);
    const dLng = (dLng0 * 180.0) / (a / sqrtMagic * Math.cos(radLat) * Math.PI);
    return { lng: lng + dLng, lat: lat + dLat };
}

/**
 * GCJ-02 → WGS-84。
 *
 * 偏移量随经纬度缓慢变化（城市范围内 50 m 量级），所以**按点求**，不要拿包围盒中心
 * 算一个常数顶全城——那是几百米级的误差来源。
 *
 * 反解用一次迭代近似：d(g) 与 d(w) 的差别是 1e-8 度量级，比一个像素小三个数量级。
 */
function basemapGcjToWgs(gLng, gLat) {
    const d = basemapWgs2Gcj(gLng, gLat);
    return { lng: gLng - (d.lng - gLng), lat: gLat - (d.lat - gLat) };
}

/** 瓦片坐标 → 线网坐标系下的经纬度（按配置决定要不要去 GCJ 偏移） */
function basemapTileToWgs(lon, lat) {
    return basemapCfg && basemapCfg.gcj ? basemapGcjToWgs(lon, lat) : { lng: lon, lat: lat };
}

/**
 * 手工纠偏量归一化。JSON 里写 `basemap.offset: [东移经度, 北移纬度]`，
 * 也接受 `{"lon":..,"lat":..}` 写法；单位是度，0.001° ≈ 100 m。
 */
function basemapNormalizeOffset(v) {
    if (!v) return [0, 0];
    if (Array.isArray(v) && v.length >= 2) {
        return [Number(v[0]) || 0, Number(v[1]) || 0];
    }
    if (typeof v === 'object') {
        return [Number(v.lon || v.dLon) || 0, Number(v.lat || v.dLat) || 0];
    }
    return [0, 0];
}

/** 解析 JSON 顶层的 basemap 字段；dir 相对当前页面解析，方便整包放进 assets。 */
function basemapParseCfg(data) {
    const raw = data && (data.basemap || (data.layout && data.layout.basemap));
    if (!raw || !raw.dir) return null;
    let base;
    try {
        base = new URL(String(raw.dir).replace(/\/?$/, '/'), mapBaseUrl || document.baseURI).href;
    } catch (e) {
        console.warn('底图目录解析失败:', raw.dir, e);
        return null;
    }
    return {
        base: base,
        zmin: raw.zmin || 10,
        zmax: raw.zmax || 14,
        ext: raw.ext || 'png',
        gcj: raw.source === 'amap',
        // 手工纠偏：底图整体往东/北挪多少度。瓦片源本身有系统性偏差（或者坐标是
        // 手绘/第三方拼的）时，用它把图对到线网上，不用改代码。
        offset: basemapNormalizeOffset(raw.offset),
        attribution: raw.attribution || ''
    };
}

/** 当前倍率下该用哪一层瓦片：让一块 256px 瓦片在屏幕上大约也是 256px */
function basemapZ() {
    if (!basemapCfg || !mapXScale) return 10;
    const dom = mapXScale.domain();
    const lonRange = dom[1] - dom[0];
    if (!lonRange || !mapInnerSize) return basemapCfg.zmin;
    const k = currentZoomK || 1;
    const z = Math.log2(360 * mapInnerSize * k / (256 * lonRange));
    // 向上取整：宁可让瓦片被缩小显示，也不要放大——放大会把细路网糊成一片灰
    return Math.max(basemapCfg.zmin, Math.min(basemapCfg.zmax, Math.ceil(z)));
}

/** 清掉图层和缓存（换城市 / 重绘时调用） */
function basemapReset() {
    if (basemapLayer) basemapLayer.remove();
    basemapLayer = null;
    basemapTiles.clear();
    basemapCfg = null;
}

/** 建图层：必须插在 g 的第一个孩子，才能压在线网下面 */
function basemapInit(data) {
    basemapReset();
    basemapCfg = basemapParseCfg(data);
    if (!basemapCfg || !g) return;
    basemapLayer = g.insert('g', ':first-child').attr('class', 'basemap');
    basemapUpdateButton();
    basemapRebuild();
}

/** 合并重建：一次缩放里只重建一帧 */
function basemapSchedule() {
    if (basemapTimer) clearTimeout(basemapTimer);
    basemapTimer = setTimeout(() => {
        basemapTimer = 0;
        basemapRebuild();
    }, 120);
}

/** 按当前视口和倍率，铺出需要的瓦片 */
function basemapRebuild() {
    if (!basemapLayer || !basemapCfg || !mapXScale || !svg) return;
    if (!basemapWanted) {
        basemapLayer.style('display', 'none');
        return;
    }
    basemapLayer.style('display', null);

    const z = basemapZ();
    const n = Math.pow(2, z);
    const t = d3.zoomTransform(svg.node());
    const k = t.k || 1;

    // 视口四角 → 地图坐标 → 经纬度
    const xa = (0 - t.x) / k, xb = (window.innerWidth - t.x) / k;
    const ya = (0 - t.y) / k, yb = (window.innerHeight - t.y) / k;
    const lonA = mapXScale.invert(Math.min(xa, xb));
    const lonB = mapXScale.invert(Math.max(xa, xb));
    const latA = mapYScale.invert(Math.min(ya, yb));
    const latB = mapYScale.invert(Math.max(ya, yb));
    const lonMin = Math.min(lonA, lonB), lonMax = Math.max(lonA, lonB);
    const latMin = Math.min(latA, latB), latMax = Math.max(latA, latB);

    const lon2tx = lng => ((lng + 180) / 360) * n;
    const lat2ty = lat => {
        const s = Math.sin(Math.max(-85.05, Math.min(85.05, lat)) * Math.PI / 180);
        return (0.5 - Math.log((1 + s) / (1 - s)) / (4 * Math.PI)) * n;
    };

    let tx0 = Math.floor(lon2tx(lonMin)), tx1 = Math.floor(lon2tx(lonMax));
    let ty0 = Math.floor(lat2ty(latMax)), ty1 = Math.floor(lat2ty(latMin));
    // 瓦片编号是 GCJ 坐标下的，视口边界是线网坐标（WGS），先换算再取整——
    // 直接用 WGS 取整会差 0.005° 左右，z13 下就是几十块瓦片，边缘会缺。
    if (basemapCfg.gcj) {
        const g0 = basemapWgs2Gcj(lonMin, latMax);
        const g1 = basemapWgs2Gcj(lonMax, latMin);
        tx0 = Math.floor(lon2tx(g0.lng));
        tx1 = Math.floor(lon2tx(g1.lng));
        ty0 = Math.floor(lat2ty(g0.lat));
        ty1 = Math.floor(lat2ty(g1.lat));
    }
    // 夹进有效范围，同时避免视口跑到城市外时去请求一堆不存在的瓦片
    tx0 = Math.max(0, tx0); tx1 = Math.min(n - 1, tx1);
    ty0 = Math.max(0, ty0); ty1 = Math.min(n - 1, ty1);
    if (tx1 < tx0 || ty1 < ty0) return;
    if ((tx1 - tx0 + 1) * (ty1 - ty0 + 1) > 64) {   // 兜底：算歪了就别铺
        console.warn('底图瓦片数异常，跳过本次绘制', z, tx0, tx1, ty0, ty1);
        return;
    }

    const offLon = basemapCfg.offset[0];
    const offLat = basemapCfg.offset[1];
    const need = new Set();

    for (let tx = tx0; tx <= tx1; tx++) {
        for (let ty = ty0; ty <= ty1; ty++) {
            const lonL = (tx / n) * 360 - 180;
            const lonR = ((tx + 1) / n) * 360 - 180;
            const latT = Math.atan(Math.sinh(Math.PI * (1 - 2 * ty / n))) * 180 / Math.PI;
            const latB = Math.atan(Math.sinh(Math.PI * (1 - 2 * (ty + 1) / n))) * 180 / Math.PI;

            // 瓦片四角各自换算回线网坐标（GCJ 偏移逐点算），再套手工纠偏，
            // 最后走同一套线性投影，和线网共用坐标系，天然对齐
            const p1 = basemapTileToWgs(lonL, latT);
            const p2 = basemapTileToWgs(lonR, latB);
            const x1 = mapXScale(p1.lng + offLon), x2 = mapXScale(p2.lng + offLon);
            const y1 = mapYScale(p1.lat + offLat), y2 = mapYScale(p2.lat + offLat);

            const key = z + '/' + tx + '/' + ty;
            need.add(key);
            let img = basemapTiles.get(key);
            if (!img) {
                img = basemapLayer.append('image')
                    .attr('class', 'basemap-tile')
                    .attr('preserveAspectRatio', 'none')
                    .attr('href', basemapCfg.base + z + '/' + tx + '/' + ty + '.' + basemapCfg.ext);
                basemapTiles.set(key, img);
            }
            img.attr('x', Math.min(x1, x2))
                .attr('y', Math.min(y1, y2))
                .attr('width', Math.abs(x2 - x1))
                .attr('height', Math.abs(y2 - y1));
        }
    }

    // 回收不再需要的瓦片
    for (const [key, el] of basemapTiles) {
        if (!need.has(key)) {
            el.remove();
            basemapTiles.delete(key);
        }
    }
}

/** 开关按钮状态 */
function basemapUpdateButton() {
    const btn = document.getElementById('basemap-toggle');
    if (!btn) return;
    btn.hidden = !basemapCfg;
    btn.setAttribute('aria-pressed', basemapWanted && basemapCfg ? 'true' : 'false');
    btn.classList.toggle('on', !!(basemapWanted && basemapCfg));
}

function basemapToggle() {
    basemapWanted = !basemapWanted;
    try { localStorage.setItem('map.basemap', basemapWanted ? '1' : '0'); } catch (e) { /* 忽略 */ }
    mapHasBasemap = !!basemapCfg && basemapWanted;
    basemapUpdateButton();
    basemapRebuild();
    // 底图一开一关，四周留不留白就变了，重新按新语义取景一次
    zoomToPoints(null);
}


// 历史模式的取景框下限：不小于「今天这张网」包围盒的这个比例。
// 太小（比如直接按 1969 年那 17 个站取景）会让早期档位糊满整屏，和后面几档的
// 尺度感完全断掉；太大又会把一根线压成一条头发丝，站名全糊。0.35 是实测下来
// 1969 那根线既看得出形状、站名又还能认的折中值。
const HISTORY_MIN_FRAME = 0.15;

// 显示模式：false = 现在模式（默认），true = 未来模式。
// 由 Android 通过 loadDataFromAndroid(json, futureMode) 注入。
//   - 现在模式：显示当前运营线路，隐藏仅未来规划方向（is_future），但显示将撤销方向（is_future_removed）。
//   - 未来模式：显示未来规划方向（is_future），隐藏将撤销方向（is_future_removed）。
let futureMode = false;

/**
 * 该方向在当前显示模式下是否应参与绘制。
 * is_future 与 is_future_removed 完全对称，取决于 futureMode。
 */
function isDirectionVisible(dir) {
    // 历史模式：快照里没有 is_future / is_future_removed，全部方向都要画。
    // 在这里短路掉双轴判断，避免现网数据里的未来标记串进历史快照。
    if (historyMode) return true;
    const isFuture = dir.isFuture === true || dir.is_future === true;
    const isRemoved = dir.isFutureRemoved === true || dir.is_future_removed === true;
    if (isFuture) return futureMode === true;      // 未来方向仅未来模式显示
    if (isRemoved) return futureMode !== true;     // 将撤销方向仅现在模式显示
    return true;
}

// 缩放样式更新调度
let updateScheduled = false;
let pendingK = 1;
let styleUpdatePending = false;
let pendingZoomK = 1;

// 已开通站点集合（在 drawMap 中填充）
const activeStationSet = new Set();

// 数据字段保留「共线/贯通」用于识别，界面显示时去掉这些字样。
function cleanLineDisplayName(name) {
    return (name || '').replace(/共线/g, '').replace(/贯通/g, '');
}

function serviceSegments(directions) {
    const edgeKey = (a, b) => JSON.stringify(a < b ? [a, b] : [b, a]);
    const active = directions.filter(dir => isDirectionVisible(dir) && dir.stationNames.length > 1);
    const byId = new Map(active.filter(dir => dir.dirObj.id != null).map(dir => [dir.dirObj.id, dir]));
    const edges = new Map(active.map(dir => {
        const names = dir.stationNames;
        const ends = dir.isLoop ? [...names.slice(1), names[0]] : names.slice(1);
        return [dir.key, ends.map((end, index) => edgeKey(names[index], end))];
    }));
    const shared = new Map(active.map(dir => [dir.key, new Set()]));
    const through = new Map(active.map(dir => [dir.key, new Set()]));
    for (const dir of active) {
        const ownEdges = edges.get(dir.key);
        for (const id of dir.dirObj.via_directions || []) {
            const other = byId.get(id);
            if (!other || other.lineId === dir.lineId) continue;
            const otherEdges = new Set(edges.get(other.key));
            const overlap = ownEdges.filter(edge => otherEdges.has(edge));
            for (const edge of overlap) {
                shared.get(dir.key).add(edge);
                shared.get(other.key).add(edge);
            }
            // VIA 方向驶入其他线路时，用虚线标出它借用的区段。
            if (overlap.length > 0 && overlap.length < ownEdges.length) {
                for (const edge of overlap) through.get(dir.key).add(edge);
            } else if (overlap.length === 0 && !dir.isLoop && !other.isLoop) {
                // 贯通方向也可能只在端点衔接，没有重叠的站间区段。
                if (dir.stationNames.at(-1) === other.stationNames[0]) {
                    through.get(dir.key).add(ownEdges.at(-1));
                    through.get(other.key).add(edges.get(other.key)[0]);
                } else if (other.stationNames.at(-1) === dir.stationNames[0]) {
                    through.get(other.key).add(edges.get(other.key).at(-1));
                    through.get(dir.key).add(ownEdges[0]);
                }
            }
        }
    }
    // 说明：线路名里带「/」「共线」「贯通」的（1号线/八通线、4号线/大兴线、深圳2号线/8号线…）
    // 不再整条标成共线——那样会在整条线上盖一层黄色虚线，看起来像"线路被染黄 + 变粗"。
    // 只有真的声明了 via_directions（一条线借另一条线的轨道）才用橙色标出借道区段。
    return new Map(active.map(dir => [dir.key, edges.get(dir.key).map(edge =>
        through.get(dir.key).has(edge) ? 'through' : null
    )]));
}

// ============================================================
//  主绘图函数
// ============================================================
function drawMap(data) {
    metroData = data;
    // drawMap 是渲染入口：先建立可复用索引，再创建 SVG 图层和交互处理器。
    const stations = Array.isArray(data.stations)
        ? Object.fromEntries(data.stations.map(station => [station.name, station]))
        : data.stations;
    const lines = data.lines;
    const keyCity = data.key_city;
    d3.select("#loading").style("display", "none");

    // --- 填充 activeStationSet（当前显示模式下在营站点） ---
    activeStationSet.clear();
    for (const lineInfo of Object.values(lines)) {
        for (const dir of lineInfo.direction) {
            if (isDirectionVisible(dir)) {
                for (const st of dir.station) {
                    activeStationSet.add(st.name);
                }
            }
        }
    }

    // --- 1. 解析方向：把 JSON 方向转换为绘图和筛选都能复用的轻量对象。 ---
    rawDirections = [];
    const stationToDirKeys = {};
    for (const [lineId, lineInfo] of Object.entries(lines)) {
        lineInfo.direction.forEach((dir, idx) => {
            const dirKey = lineId + '|' + idx;
            const city = dir.city || lineInfo.city || keyCity;
            const rawName = lineInfo.name || lineId;
            const baseName = cleanLineDisplayName(rawName) || rawName;
            const groupKey = (city !== keyCity) ? city + baseName : baseName;
            const displayName = groupKey;
            const color = lineInfo.color || '#888';
            const isLoop = dir.is_loop || false;
            const stationNames = dir.station.map(s => s.name);
            const isFuture = dir.is_future === true;
            const isFutureRemoved = dir.is_future_removed === true;

            rawDirections.push({
                key: dirKey,
                groupKey: groupKey,
                displayName: displayName,
                lineName: rawName,
                color: color,
                stationNames: stationNames,
                isLoop: isLoop,
                lineId: lineId,
                isFuture: isFuture,
                isFutureRemoved: isFutureRemoved,
                visible: isDirectionVisible(dir),
                dirIndex: idx,
                dirObj: dir,
                segmentTypes: dir.segment_types || [],
                expressStops: dir.express_stops || [],
                routings: dir.routings || []
            });

            stationNames.forEach(name => {
                if (!stationToDirKeys[name]) stationToDirKeys[name] = new Set();
                stationToDirKeys[name].add(dirKey);
            });
        });
    }

    // --- 2. 建立 dirKey → groupKey 映射 ---
    dirKeyToGroupKey = new Map();
    for (const dir of rawDirections) {
        dirKeyToGroupKey.set(dir.key, dir.groupKey);
    }

    // --- 3. 收集快车停靠站及其线路颜色 ---
    const expressColorByStation = {};
    const expressLinesByStation = {};
    rawDirections.forEach(dir => {
        if (!dir.expressStops || dir.expressStops.length === 0) return;
        dir.expressStops.forEach(name => {
            if (!expressColorByStation[name]) expressColorByStation[name] = [];
            if (!expressColorByStation[name].includes(dir.color)) expressColorByStation[name].push(dir.color);
            if (!expressLinesByStation[name]) expressLinesByStation[name] = [];
            if (!expressLinesByStation[name].some(e => e.color === dir.color)) {
                expressLinesByStation[name].push({ name: dir.displayName, color: dir.color });
            }
        });
    });

    // --- 4. 收集交路信息：站点 → 交路名称列表（含线路显示名） ---
    const routingByStation = {};
    rawDirections.forEach(dir => {
        if (!dir.routings || dir.routings.length === 0) return;
        dir.routings.forEach(routing => {
            if (!routing || !routing.name || !Array.isArray(routing.stations)) return;
            routing.stations.forEach(name => {
                if (!routingByStation[name]) routingByStation[name] = [];
                const label = dir.displayName + '·' + routing.name;
                if (!routingByStation[name].includes(label)) {
                    routingByStation[name].push({ text: label, color: dir.color });
                }
            });
        });
    });

    // --- 5. 合并同组线路（同名线路的多个方向），用于图例和高亮状态。 ---
    // 只合并当前模式可见的方向，避免图例出现地图上并不存在的线路。
    const groupMap = new Map();
    for (const dir of rawDirections) {
        if (!dir.visible) continue;
        const key = dir.groupKey;
        if (!groupMap.has(key)) {
            groupMap.set(key, {
                keys: [],
                color: dir.color,
                stationNamesSet: new Set(),
                isLoop: dir.isLoop
            });
        }
        const group = groupMap.get(key);
        group.keys.push(dir.key);
        dir.stationNames.forEach(s => group.stationNamesSet.add(s));
        if (dir.isLoop) group.isLoop = true;
    }

    mergedLines = [];
    for (const [groupKey, group] of groupMap) {
        mergedLines.push({
            groupKey: groupKey,
            displayName: groupKey,
            keys: group.keys,
            color: group.color,
            stationNames: Array.from(group.stationNamesSet),
            isLoop: group.isLoop
        });
    }
    mergedLines.sort((a, b) => compareLineName(a.displayName, b.displayName));

    // --- 6. 坐标转换 ---
    const coords = Object.values(stations).map(s => [s.lon, s.lat]);
    const allLons = coords.map(c => c[0]);
    const allLats = coords.map(c => c[1]);
    const minLon = Math.min(...allLons);
    const maxLon = Math.max(...allLons);
    const minLat = Math.min(...allLats);
    const maxLat = Math.max(...allLats);

    const width = window.innerWidth;
    const height = window.innerHeight;
    const margin = 20;

    const lonRange = maxLon - minLon || 0.01;
    const latRange = maxLat - minLat || 0.01;

    // 底图瓦片只覆盖城市 bbox，也就是和线网包围盒同样大的一块。
    // 所以「四周留白」其实是 bbox 之外没有瓦片的地方——只要有底图，就该放大到铺满。
    const rawBasemap = data.basemap || (data.layout && data.layout.basemap);
    const hasBasemap = !!(rawBasemap && rawBasemap.dir);
    // 注意这里要连「用户此刻开没开底图」一起看：关掉底图后四周是白纸，
    // 再按 cover 铺满就会把边缘站点裁掉（历史模式里 1969 那根线就是这么被切成半截的）。
    mapHasBasemap = hasBasemap && basemapWanted;

    // 经纬度用**同一个**像素比例（等比），再整体居中：
    //   - 等比才不会把路网/瓦片拉变形（两个轴各自铺满会让纵向比横向多出 10% 左右，瓦片是椭的）；
    //   - 有底图 → 取 max（cover，放大到填满，多出来的部分裁掉）；
    //     没底图 → 取 min（contain，整张线网必须都在视野里，不能切站）。
    const fitContain = Math.min((width - 2 * margin) / lonRange,
                                (height - 2 * margin) / latRange) * 0.94;
    const fitCover = Math.max(width / lonRange, height / latRange);
    const scale = hasBasemap ? fitCover : fitContain;
    const drawW = lonRange * scale;
    const drawH = latRange * scale;
    const left = (width - drawW) / 2;
    const top = (height - drawH) / 2;

    const xScale = d3.scaleLinear()
        .domain([minLon, maxLon])
        .range([left, left + drawW]);

    const yScale = d3.scaleLinear()
        .domain([minLat, maxLat])
        .range([top + drawH, top]);

    // 底图图层复用这套投影：瓦片四角走同一对 scale，所以和线网天然对齐
    mapXScale = xScale;
    mapYScale = yScale;
    // basemapZ() 只拿它推瓦片层级，语义是「经度全跨度对应多少像素」，即绘制宽度
    mapInnerSize = drawW;

    // --- 7. 清空容器 ---
    d3.select("#container").selectAll("*").remove();
    const loading = d3.select("#container").append("div").attr("id", "loading").style("display", "none");

    // --- 8. SVG ---
    svg = d3.select("#container")
        .append("svg")
        .attr("width", width)
        .attr("height", height)
        .style("background", "transparent");

    updateScheduled = true;

    // --- 9. Zoom ---
    zoomBehavior = d3.zoom()
        .scaleExtent([0.001, 100])
        .on("zoom", (event) => {
            const transform = event.transform;
            g.attr("transform", transform);
            const k = transform.k;
            currentZoomK = k;
            pendingK = k;

            // 缩放停下后再换瓦片层级，避免每一帧都重建 <image>
            basemapSchedule();

            // 实时更新位置和大小（这些必须立即变化，否则视觉跳跃）
            const base = labelBaseSize();
            stationLabels
                .attr("y", d => d.y - base / k)
                .attr("font-size", Math.min(labelMaxSize(), Math.max(1, base / k)) + "px");

            stationCircles
                .attr("r", Math.min(0.3, Math.max(5, 2 / k)));

            // 样式更新（透明度、宽度等）延迟合并
            if (!updateScheduled) {
                updateScheduled = true;
                requestAnimationFrame(() => {
                    updateScheduled = false;
                    applyStylesSmoothly(pendingK);
                });
            }
        });

    svg.call(zoomBehavior);
    g = svg.append("g");

    // 历史模式换档时整层淡入一下，压掉「整帧替换」的硬切感；
    // 正常视图不动，免得每次进页面都闪。
    // 生长动画的时长和下面对齐（380ms / 220ms），两者叠加才是「线在长」的观感。
    if (historyMode) {
        // 从 0.72 起淡入，不要从 0：局部生长时老段本来就该一直看得见，
        // 整层从透明浮上来会让它闪一下。
        g.style("opacity", 0.72)
            .transition().duration(220).ease(d3.easeCubicOut)
            .style("opacity", 1);
    }

    // --- 9.5 底图图层（离线瓦片）：插在 g 的最前面，压在一切线网之下 ---
    basemapInit(data);

    // --- 10. 构建平台坐标查找表（优先平台坐标绘制线路） ---
    const platformCoordLookup = {};
    for (const [stationName, stationInfo] of Object.entries(stations)) {
        if (stationInfo.lines) {
            for (const lineInfo of stationInfo.lines) {
                if (lineInfo.platform_coord) {
                    if (!platformCoordLookup[stationName]) platformCoordLookup[stationName] = {};
                    platformCoordLookup[stationName][lineInfo.id] = {
                        lon: lineInfo.platform_coord.lon,
                        lat: lineInfo.platform_coord.lat
                    };
                }
            }
        }
    }

    // --- 定义坐标获取函数（优先平台坐标） ---
    function getCoord(stationName, lineId) {
        if (platformCoordLookup[stationName] && platformCoordLookup[stationName][lineId]) {
            const pc = platformCoordLookup[stationName][lineId];
            return { x: xScale(pc.lon), y: yScale(pc.lat) };
        } else {
            const st = stationData.find(d => d.name === stationName);
            return st ? { x: st.x, y: st.y } : null;
        }
    }

    // --- 11. 站点数据（包含换乘/快车/交路/暂缓等判断） ---
    stationData = Object.entries(stations).map(([name, info]) => {
        const dirKeys = Array.from(stationToDirKeys[name] || []);

        // 判断是否属于已开通方向
        const isActive = activeStationSet.has(name);

        // 是否只属于当前模式下不可见的方向（未来方向在现在模式隐藏；将撤销方向在未来模式隐藏）
        const isFutureOnly = !isActive && dirKeys.length > 0 &&
            dirKeys.every(k => {
                const dir = rawDirections.find(d => d.key === k);
                return dir && !dir.visible;
            });

        // 换乘站判断（基于不同 groupKey）：只统计当前时间轴可见的方向，
        // 否则未开通线路途经的站会被误高亮成换乘站（例：广州 10 号线开通前，
        // 岗顶/石牌桥只属于 3 号线，不该亮粉色）
        const uniqueGroupKeys = new Set();
        dirKeys.forEach(k => {
            const dir = rawDirections.find(di => di.key === k);
            if (dir && dir.visible) {
                const gk = dirKeyToGroupKey.get(k);
                if (gk) uniqueGroupKeys.add(gk);
            }
        });
        const isTransfer = uniqueGroupKeys.size > 1;

        return {
            name,
            // 历史模式：站点的非运营状态与当时的叫法（缺省即正常运营 / 用今名）
            status: historyStatusMap.get(name) || null,
            labelName: historyDisplayMap.get(name) || name,
            statusColor: historyStationColor(name),
            lon: info.lon,
            lat: info.lat,
            x: xScale(info.lon),
            y: yScale(info.lat),
            dirKeys: dirKeys,
            isActive: isActive,
            isFutureOnly: isFutureOnly,
            isTransfer: isTransfer,
            expressColors: expressColorByStation[name] || [],
            expressLines: expressLinesByStation[name] || [],
            routingInfos: routingByStation[name] || [],
            otherNames: info.other_names || [],
            pendingLines: (() => {
                const seen = new Set();
                const result = [];
                for (const l of (info.lines || [])) {
                    if (l.status !== 'pending') continue;
                    const dir = rawDirections.find(d => d.lineId === l.id);
                    const lname = dir ? dir.displayName : l.id;
                    if (seen.has(lname)) continue;
                    seen.add(lname);
                    result.push({ name: lname, color: dir ? dir.color : '#888' });
                }
                return result;
            })()
        };
    }).filter(d => !d.isFutureOnly && d.dirKeys.length > 0);
    // 只画「真的落在某条可见线路上」的站：
    // - isFutureOnly：只属于当前模式不可见的方向；
    // - dirKeys 为空：站点表里有坐标、但没有任何方向引用它（西郊线、京雄城际等不在本图里的线路），
    //   这类站会渲染成一个孤零零的灰点 + 灰字，看着像"空站点"，直接不画。

    // --- 12. 路径数据（按当前显示模式过滤方向） ---
    const pathData = [];
    const services = serviceSegments(rawDirections);
    for (const dir of rawDirections) {
        if (!dir.visible) continue; // 不绘制当前模式下不可见的方向
        const stationNames = dir.stationNames;
        if (stationNames.length < 2) continue;

        const coordinates = stationNames
            .map(name => {
                const coord = getCoord(name, dir.lineId);
                return coord ? { x: coord.x, y: coord.y } : null;
            });
        const pts = coordinates.filter(p => p !== null);

        if (pts.length < 2) continue;

        const isLoop = dir.isLoop;
        const smoothPoints = generateSmoothPoints(pts, isLoop, 10);
        let d = "";
        if (smoothPoints.length > 0) {
            d = "M" + smoothPoints.map(p => p.join(",")).join("L");
            if (isLoop) d += "Z";
        } else {
            d = "M" + pts.map(p => p.x + "," + p.y).join("L");
            if (isLoop) d += "Z";
        }

        pathData.push({
            key: dir.key,
            groupKey: dir.groupKey,
            displayName: dir.displayName,
            color: dir.color,
            d: d,
            isFuture: false,
            strokeDasharray: 'none',
            strokeWidth: 1.2,
            opacity: 1.0,
            segmentTypes: dir.segmentTypes || [],
            effectiveStationNames: stationNames,
            smoothPoints: smoothPoints,
            pts: pts,
            coordinates: coordinates,
            services: services.get(dir.key) || []
        });
    }

    // --- 13. 区域图层（已移除，不绘制区域信息） ---

    // --- 14. 背景图片图层（置于最底层，在区域图层之下） ---
    const backgrounds = data.backgrounds || [];
    if (backgrounds.length > 0) {
        const bgGroup = g.insert("g", ":first-child").attr("class", "backgrounds");
        backgrounds.forEach(bg => {
            if (!bg.Src || !bg.Bounds || bg.Bounds.length !== 4) return;
            const bx = xScale(bg.Bounds[0]);
            const by = yScale(bg.Bounds[3]);
            const bw = xScale(bg.Bounds[2]) - xScale(bg.Bounds[0]);
            const bh = yScale(bg.Bounds[1]) - yScale(bg.Bounds[3]);
            const mimeType = bg.Type === 'svg' ? 'image/svg+xml' : 'image/png';
            const href = `data:${mimeType};base64,${bg.Src}`;
            bgGroup.append("image")
                .attr("x", bx)
                .attr("y", by)
                .attr("width", Math.max(bw, 1))
                .attr("height", Math.max(bh, 1))
                .attr("href", href)
                .attr("preserveAspectRatio", "none")
                .attr("opacity", bg.Opacity != null ? bg.Opacity : 1)
                .attr("pointer-events", "none");
        });
    }

    // --- 15. 绘制线路 ---
    pathGroup = g.append("g").attr("class", "paths");
    pathElements = pathGroup.selectAll(".line-path")
        .data(pathData)
        .enter()
        .append("path")
        .attr("class", "line-path")
        .attr("d", d => d.d)
        .attr("stroke", d => d.color)
        .attr("stroke-width", 1.0)
        .attr("opacity", 1)
        .attr("data-group", d => d.groupKey)
        .attr("data-key", d => d.key);

    // --- 15.1 历史模式：这一档新通车的运营区段「长出来」 ---
    // 段级 diff 只能按站名集合判：direction 的 _h{i} 下标会随段数变化，比 id 会把
    // 没动过的段也当成新段。history.js 已经把生长计划放进 window.__historyGrow：
    //   all  = 整条从零长起
    //   tail = 老段是前缀（线路延长），只长接缝右边那截
    //   head = 老段是后缀（并线后补了西边一段），从接缝往左长
    // 两种局部生长的做法都是「用 dash 把老段那一截撑住，只让新的一截显形」，
    // 老段全程保持可见，不会闪。
    if (historyMode && window.__historyGrow && window.__historyGrow.length) {
        const plan = new Map(window.__historyGrow.map(p => [p.key, p]));
        pathElements.each(function () {
            const info = plan.get(this.getAttribute("data-key"));
            if (!info) return;
            let L = 0;
            try { L = this.getTotalLength(); } catch (e) { return; }
            if (!L) return;
            const el = d3.select(this);
            const f = Math.max(0, Math.min(1, info.f || 0));
            const junction = L * f;

            if (info.mode === 'tail') {
                // 可见区间 [0, junction] 是老段，一直亮着；dash 长度从 junction 涨到 L，
                // 看起来就是「从接缝往右长出去」。注意别用负 offset 去只显尾巴——
                // 那样会把老段一起藏掉（试过，整条线消失只剩一个红点）。
                el.attr("stroke-dasharray", junction + " " + L)
                    .attr("stroke-dashoffset", 0)
                    .transition().duration(380).ease(d3.easeCubicOut)
                    .attrTween("stroke-dasharray", () => t => (junction + (L - junction) * t) + " " + L)
                    .on("end interrupt", function () { resetDash(this); });
            } else if (info.mode === 'head') {
                // 可见区间从 [junction, L] 扩到 [0, L]
                el.attr("stroke-dasharray", (L - junction) + " " + L)
                    .attr("stroke-dashoffset", -junction)
                    .transition().duration(380).ease(d3.easeCubicOut)
                    .attrTween("stroke-dasharray", () => t => (L - junction * (1 - t)) + " " + L)
                    .attrTween("stroke-dashoffset", () => t => -(junction * (1 - t)))
                    .on("end interrupt", function () { resetDash(this); });
            } else {
                el.attr("stroke-dasharray", L + " " + L)
                    .attr("stroke-dashoffset", L)
                    .transition().duration(420).ease(d3.easeCubicOut)
                    .attr("stroke-dashoffset", 0)
                    .on("end interrupt", function () { resetDash(this); });
            }
        });
        window.__historyGrow = null;
    }

    // --- 16. 路段类型叠加层（高架/地下/地面） ---
    const segmentOverlayGroup = pathGroup.append("g").attr("class", "segment-overlay");
    const segPerSegment = 10;
    pathData.forEach(pd => {
        if (!pd.segmentTypes || pd.segmentTypes.length === 0) return;
        const names = pd.effectiveStationNames;
        const sp = pd.smoothPoints;
        const rawPts = pd.pts;
        if (!names || names.length < 2) return;

        pd.segmentTypes.forEach(seg => {
            const fromIdx = names.indexOf(seg.from);
            const toIdx = names.indexOf(seg.to);
            if (fromIdx < 0 || toIdx < 0) return;

            // 确保顺序正确（from 在 to 之前）
            let idxA = Math.min(fromIdx, toIdx);
            let idxB = Math.max(fromIdx, toIdx);
            if (idxB - idxA !== 1) return; // 只处理相邻站

            // 从平滑点中提取该段的子路径
            let segD = "";
            if (sp && sp.length > 0) {
                const startIdx = idxA * segPerSegment;
                const endIdx = Math.min((idxA + 1) * segPerSegment, sp.length);
                const subPts = sp.slice(startIdx, endIdx + 1);
                if (subPts.length > 0) {
                    segD = "M" + subPts.map(p => p.join(",")).join("L");
                }
            }
            if (!segD && rawPts && rawPts.length > idxA) {
                const p1 = rawPts[idxA];
                const p2 = rawPts[idxB] || rawPts[idxA];
                segD = `M${p1.x},${p1.y}L${p2.x},${p2.y}`;
            }
            if (!segD) return;

            const segType = (seg.type || '').toLowerCase();
            let dashArray = 'none';
            let strokeWidth = 0.45;
            if (segType === 'underground') {
                dashArray = '1.2,0.6';
            } else if (segType === 'ground') {
                dashArray = '0.3,0.45';
                strokeWidth = 0.35;
            } else if (segType === 'elevated') {
                dashArray = '1.8,0.3,0.3,0.3';
            }

            segmentOverlayGroup.append("path")
                .attr("class", "segment-overlay-path")
                .attr("d", segD)
                .attr("stroke", pd.color)
                .attr("stroke-width", strokeWidth)
                .attr("stroke-dasharray", dashArray)
                .attr("fill", "none")
                .attr("opacity", pd.isFuture ? 0.5 : 0.85)
                .attr("stroke-linecap", "round")
                .attr("stroke-linejoin", "round")
                .attr("pointer-events", "none");
        });
    });

    // --- 16b. 借道 / 贯通叠加层 ---
    // 只给「声明了 via_directions 的借道区段」画一条橙色细虚线，宽度明显小于主线（0.8~1.0），
    // 不改变线路本身的颜色和粗细。共线（黄色）叠加层已取消。
    const serviceOverlayGroup = pathGroup.append("g").attr("class", "service-overlay");
    pathData.forEach(pd => {
        const services = pd.services || [];
        if (services.length === 0) return;
        const names = pd.effectiveStationNames;
        const sp = pd.smoothPoints;
        const rawPts = pd.pts;
        if (!names || names.length < 2) return;

        services.forEach((kind, i) => {
            if (kind !== 'through') return;
            if (i + 1 >= names.length) return; // 环线闭合段不画叠加层

            let segD = "";
            if (sp && sp.length > 0) {
                const startIdx = i * segPerSegment;
                const endIdx = Math.min((i + 1) * segPerSegment, sp.length);
                const subPts = sp.slice(startIdx, endIdx + 1);
                if (subPts.length > 0) segD = "M" + subPts.map(p => p.join(",")).join("L");
            }
            if (!segD && rawPts && rawPts.length > i + 1) {
                segD = `M${rawPts[i].x},${rawPts[i].y}L${rawPts[i + 1].x},${rawPts[i + 1].y}`;
            }
            if (!segD) return;

            serviceOverlayGroup.append("path")
                .attr("class", "service-overlay-path")
                .attr("d", segD)
                .attr("stroke", "#FF7043")
                .attr("stroke-width", 0.22)
                .attr("stroke-dasharray", "0.4,0.3")
                .attr("fill", "none")
                .attr("opacity", 0.95)
                .attr("stroke-linecap", "round")
                .attr("stroke-linejoin", "round")
                .attr("pointer-events", "none");
        });
    });

    // --- 17. 站点（圆 + 标签） ---
    stationGroup = g.append("g").attr("class", "stations");

    stationCircles = stationGroup.selectAll(".station")
        .data(stationData)
        .enter()
        .append("circle")
        .attr("class", "station")
        .attr("cx", d => d.x)
        .attr("cy", d => d.y)
        .attr("r", 1.5)
        .attr("fill", d => {
            if (d.isTransfer) return "#FF45BB";
            if (d.dirKeys.length > 1) return "#FF4500";
            else if (d.dirKeys.length === 1) {
                const key = d.dirKeys[0];
                const dir = rawDirections.find(di => di.key === key);
                return dir ? dir.color : '#888';
            }
            return '#888';
        })
        .attr("stroke", "none")
        .attr("stroke-width", 0)
        .attr("opacity", 1.0)
        .style("cursor", "pointer")
        .on("mouseover", (event, d) => {
            if (!shouldRespondToEvent(d)) return;
            // 换乘标签只显示当前时间轴可见的线路：dir.visible 已按现在/未来模式算好
            // （未来方向在现在模式隐藏、将撤销方向在未来模式隐藏）。
            // 例：广州 10 号线（未来）开通前，岗顶的提示只显示 3 号线；未来模式下
            // 3 号线支线撤销后，岗顶只显示 10 号线。
            const nameSet = new Map();
            d.dirKeys.forEach(k => {
                const dir = rawDirections.find(di => di.key === k);
                if (dir && dir.visible && !nameSet.has(dir.displayName)) {
                    nameSet.set(dir.displayName, dir.color);
                }
            });
            const sortedEntries = Array.from(nameSet.entries()).sort((a, b) => compareLineName(a[0], b[0]));

            let cardsHtml = '';
            sortedEntries.forEach(([displayName, color]) => {
                const textColor = getContrastTextColor(color);
                cardsHtml += `<span class="line-tag" style="background-color:${color}; color:${textColor};">${displayName}</span>`;
            });

            // 光标到浮窗的偏移放在 CSS 的 transform 里（scale 之后 translate），
            // 这样浮窗整体缩小时偏移量跟着一起缩，不会出现「小浮窗离光标很远」。
            const tooltip = d3.select("#tooltip");
            tooltip.select(".station-name").text(d.name);
            tooltip.select(".line-tag-container").html(cardsHtml);

            tooltip
                .style("opacity", 1)
                .style("left", event.pageX + "px")
                .style("top", event.pageY + "px");
        })
        .on("mouseout", () => {
            d3.select("#tooltip").style("opacity", 0);
        })
        .on("click", (event, d) => {
            if (d.isFutureOnly) return;
            if (!shouldRespondToEvent(d)) return;
            if (historyMode) { historyFocusStation(d.name); return; }
            showStationInfo(d.name, d.dirKeys);
        });

    // 历史模式：三种 status 的画法（§09-2.6）
    // deferred = 暂缓开通：空心虚线圆 + 灰标签；closed = 临时停运：降饱和 + 空心加斜杠
    stationCircles
        .attr("class", d => "station" + (d.status ? " station-" + d.status : ""))
        .filter(d => d.status === "deferred")
        .attr("fill", "#ffffff")
        .attr("stroke", d => d.statusColor || "#888")
        .attr("stroke-width", 0.22)
        .attr("stroke-dasharray", "0.5,0.35");
    stationCircles
        .filter(d => d.status === "closed")
        .attr("fill", "#ffffff")
        .attr("stroke", d => d.statusColor || "#888")
        .attr("stroke-width", 0.22)
        .attr("opacity", 0.6);
    if (historyMode) {
        stationGroup.selectAll(".history-slash")
            .data(stationData.filter(d => d.status === "closed"))
            .enter()
            .append("line")
            .attr("class", "history-slash")
            .attr("x1", d => d.x - 0.18).attr("y1", d => d.y - 0.18)
            .attr("x2", d => d.x + 0.18).attr("y2", d => d.y + 0.18)
            .attr("stroke", "#666").attr("stroke-width", 0.1)
            .style("pointer-events", "none");
    }

    // 长按（触屏）
    let longPressTimer = null;
    stationCircles.on("touchstart", function(event) {
        const d = d3.select(this).datum();
        if (!shouldRespondToEvent(d)) {
            clearTimeout(longPressTimer);
            return;
        }
        longPressTimer = setTimeout(() => {
            // 历史模式不进规划：长按只弹站点信息，不再回调 Android 的「设为起点/终点」
            if (historyMode) {
                historyFocusStation(d.name);
            } else {
                showStationInfo(d.name, d.dirKeys);
                if (window.Android && window.Android.onStationLongClick) {
                    window.Android.onStationLongClick(d.name);
                }
            }
            event.preventDefault();
        }, 500);
    }).on("touchend", function() {
        clearTimeout(longPressTimer);
    }).on("touchmove", function() {
        clearTimeout(longPressTimer);
    });

    // 站点标签
    stationLabels = stationGroup.selectAll(".station-label")
        .data(stationData)
        .enter()
        .append("text")
        .attr("class", "station-label")
        .attr("x", d => d.x)
        .attr("y", d => d.y - labelBaseSize())
        .attr("text-anchor", "middle")
        .attr("font-size", labelBaseSize() + "px")
        .attr("fill", d => d.status ? "#9AA0A6" : "#222")
        .attr("opacity", 1.0)
        .text(d => d.labelName)
        .style("font-family", "Microsoft YaHei, PingFang SC, sans-serif")
        .style("user-select", "none")
        .style("font-weight", "500");

    // 历史模式：早期档位站距很近，站名会叠成一团，反而看不出「哪一段断着」。
    // 这里做一次贪心避让：换乘站先占位，其余站名压到别人的就整条不画。
    historyDeclutterLabels();

    // --- 18. 绘制平台坐标（虚线空心圆） ---
    const platformCoords = [];
    for (const [stationName, lineMap] of Object.entries(platformCoordLookup)) {
        for (const [lineId, coord] of Object.entries(lineMap)) {
            const px = xScale(coord.lon);
            const py = yScale(coord.lat);
            platformCoords.push({ x: px, y: py, stationName, lineId });
        }
    }
    platformCircles = stationGroup.selectAll(".platform-coord")
        .data(platformCoords)
        .enter()
        .append("circle")
        .attr("class", "platform-coord")
        .attr("cx", d => d.x)
        .attr("cy", d => d.y)
        .attr("r", 0.2)
        .attr("fill", "none")
        .attr("stroke", "#999")
        .attr("stroke-width", 0.06)
        .style("pointer-events", "none");

    // --- 19. 快车停靠站标记（空心环，置于站点圆之上） ---
    expressStopCircles = stationGroup.selectAll(".express-stop")
        .data(stationData.filter(d => d.expressColors.length > 0))
        .enter()
        .append("circle")
        .attr("class", "express-stop")
        .attr("cx", d => d.x)
        .attr("cy", d => d.y)
        .attr("r", 0.25)
        .attr("fill", "#fff")
        .attr("fill-opacity", 0.9)
        .attr("stroke", d => d.expressColors[0])
        .attr("stroke-width", 0.08)
        .attr("data-station", d => d.name)
        .style("pointer-events", "none");

    // --- 20. 交路站点标记（虚线圆环，表示该站属于某交路） ---
    routingCircles = stationGroup.selectAll(".routing-stop")
        .data(stationData.filter(d => d.routingInfos.length > 0))
        .enter()
        .append("circle")
        .attr("class", "routing-stop")
        .attr("cx", d => d.x)
        .attr("cy", d => d.y)
        .attr("r", 0.25)
        .attr("fill", "none")
        .attr("stroke", d => d.routingInfos[0].color)
        .attr("stroke-width", 0.06)
        .attr("stroke-dasharray", "0.45,0.3")
        .attr("data-station", d => d.name)
        .style("pointer-events", "none");

    // --- 21. 临时图层（路径/高亮） ---
    tempLineGroup = g.insert('g', '.stations').attr("class", "temp-layer");

    // --- 22. 全局边界 ---
    // 历史模式下用**全部站点**的包围盒，而不是当前这一档的：
    // 1969 年只有一条横线，按它自己的包围盒去 cover 会瞬间放大到看不清；
    // 更要紧的是每换一档视野都跟着跳动，就看不出「线在长」了。
    if (stationData.length > 0) {
        const xs = stationData.map(d => d.x);
        const ys = stationData.map(d => d.y);
        globalBounds = {
            minX: Math.min(...xs), maxX: Math.max(...xs),
            minY: Math.min(...ys), maxY: Math.max(...ys)
        };
        // 历史模式：取景框跟着这一档走。
        //   - 宽度取「这一档自己的包围盒 +12% 边」，再用今天这张网的 15% 兜底，
        //     免得早期只有一条线时放大过猛；
        //   - 高度不跟着放大，只留一点点余量。给高度也设下限会出大问题：
        //     一条横线的包围盒高度接近 0，一旦把高度撑起来，contain 就会改成
        //     「按高度装下」，那条线为了迁就这个空旷的高框，会缩成屏幕中间的一小截。
        if (historyMode && historyFrameStations) {
            const frame = Object.entries(stations)
                .filter(([n]) => historyFrameStations.has(n))
                .map(([, st]) => ({ x: xScale(st.lon), y: yScale(st.lat) }));
            if (frame.length) {
                const fxs = frame.map(pt => pt.x), fys = frame.map(pt => pt.y);
                const todayW = (Math.max(...fxs) - Math.min(...fxs)) || 1;
                const tierW = globalBounds.maxX - globalBounds.minX;
                const tierH = globalBounds.maxY - globalBounds.minY;
                const fw = Math.max(tierW * 1.12, todayW * HISTORY_MIN_FRAME);
                const fh = Math.max(tierH * 1.12, fw / 3.5);
                const cx = (globalBounds.minX + globalBounds.maxX) / 2;
                const cy = (globalBounds.minY + globalBounds.maxY) / 2;
                globalBounds = {
                    minX: cx - fw / 2, maxX: cx + fw / 2,
                    minY: cy - fh / 2, maxY: cy + fh / 2
                };
            }
        }
    } else {
        globalBounds = { minX: 0, maxX: 1, minY: 0, maxY: 1 };
    }

    // --- 23. 初始状态（默认只显示换乘站） ---
    setAllMode();

    // --- 暴露全局对象供 Android 调用 ---
    window.__stationData = stationData;
    window.__mergedLines = mergedLines;
    window.__rawDirections = rawDirections;
    window.__highlightLine = highlightLine;
    window.__zoomToPoints = zoomToPoints;
    window.__drawTempLine = drawTempLine;
    window.__clearTempMode = clearTempMode;
    window.__setAllMode = setAllMode;
    window.__setRouteMode = setRouteMode;
    window.__tempLineGroup = tempLineGroup;
    window.__svg = svg;
    window.__zoom = zoomBehavior;
    window.__globalBounds = globalBounds;
    window.__metroData = data;
}

// ============================================================
//  交互函数（与 Android 共用）
// ============================================================
function shouldRespondToEvent(station) {
    // 交互命中测试与当前显示模式保持一致，避免隐藏线路仍响应点击。
    if (currentMode === 'all') {
        return true;
    }
    if (currentMode === 'highlight') {
        return station.dirKeys.some(k => {
            const gk = dirKeyToGroupKey.get(k);
            return gk === currentHighlightGroupKey;
        });
    }
    if (currentMode === 'route') {
        return routeStationNames.includes(station.name);
    }
    return true;
}

function updateStyles(k) {
    // 所有尺寸都按缩放比例反向调整，使线宽、站点和标记在屏幕上保持可读。
    const baseWidth = 1.8;
    const baseRadius = 0.1;
    const highlightFactor = 0.5;
    const dimFactor = 0.4;
    // 历史模式加粗：那一档可能只有一根线，1px 压在底图上基本看不见
    const histBoost = historyMode ? 2.4 : 1;

    const scaledWidth = Math.min(Math.max(baseWidth / k, 0.8), 1);
    const scaledRadius = Math.min(Math.max(baseRadius / k, 0.1), 0.0);

    const isHighlight = (currentMode === 'highlight');
    const isRoute = (currentMode === 'route');

    pathGroup.selectAll(".service-overlay path")
        .attr("opacity", d => isRoute || (isHighlight && d.groupKey !== currentHighlightGroupKey) ? 0.15 : 1);

    // 线路样式
    pathElements
        .attr("stroke-width", d => {
            if (isHighlight && d.groupKey === currentHighlightGroupKey) {
                return scaledWidth * highlightFactor * histBoost;
            } else if (isHighlight) {
                return scaledWidth * dimFactor * histBoost;
            } else {
                return scaledWidth * histBoost;
            }
        })
        .attr("opacity", d => {
            if (isHighlight && d.groupKey === currentHighlightGroupKey) {
                return 1;
            } else if (isHighlight) {
                return 0.15;
            } else if (isRoute) {
                return 0.15;
            } else {
                return 1;
            }
        });

    // 站点圆
    stationCircles.attr("r", scaledRadius);
    stationCircles.attr("opacity", d => {
        if (currentMode === 'all') {
            return d.isTransfer ? 1 : 0.5;
        }
        if (isHighlight) {
            const belongs = d.dirKeys.some(k => {
                const gk = dirKeyToGroupKey.get(k);
                return gk === currentHighlightGroupKey;
            });
            return belongs ? 1 : 0;
        }
        if (isRoute) {
            return routeStationNames.includes(d.name) ? 1 : 0;
        }
        return 1;
    });

    // 站点标签
    stationLabels.attr("opacity", d => {
        if (currentMode === 'all') {
            return d.isTransfer ? 1 : 0.2;
        }
        if (isRoute) {
            return routeStationNames.includes(d.name) ? 1 : 0;
        }
        if (isHighlight) {
            const belongs = d.dirKeys.some(k => {
                const gk = dirKeyToGroupKey.get(k);
                return gk === currentHighlightGroupKey;
            });
            return belongs ? 1 : 0;
        }
        return 1;
    });

    // 平台坐标圆圈随缩放调整大小
    if (platformCircles) {
        platformCircles
            .attr("r", Math.min(Math.max(0.2 / k, 0.05), 0.3))
            .attr("stroke-width", Math.min(Math.max(0.06 / k, 0.02), 0.1));
    }

    // 快车停靠站标记（空心环）随缩放调整，保持屏幕尺寸稳定
    if (expressStopCircles) {
        expressStopCircles
            .attr("r", Math.min(Math.max(0.25 / k, 0.05), 0.4))
            .attr("stroke-width", Math.min(Math.max(0.08 / k, 0.02), 0.15))
            .attr("opacity", d => {
                if (currentMode === 'all') return 1;
                if (isHighlight) {
                    const belongs = d.dirKeys.some(k => {
                        const gk = dirKeyToGroupKey.get(k);
                        return gk === currentHighlightGroupKey;
                    });
                    return belongs ? 1 : 0;
                }
                if (isRoute) {
                    return routeStationNames.includes(d.name) ? 1 : 0;
                }
                return 1;
            });
    }

    // 交路站点标记（虚线圆环）随缩放调整，保持屏幕尺寸稳定
    if (routingCircles) {
        routingCircles
            .attr("r", Math.min(Math.max(0.25 / k, 0.05), 0.4))
            .attr("stroke-width", Math.min(Math.max(0.06 / k, 0.02), 0.12))
            .attr("opacity", d => {
                if (currentMode === 'all') return 1;
                if (isHighlight) {
                    const belongs = d.dirKeys.some(k => {
                        const gk = dirKeyToGroupKey.get(k);
                        return gk === currentHighlightGroupKey;
                    });
                    return belongs ? 1 : 0;
                }
                if (isRoute) {
                    return routeStationNames.includes(d.name) ? 1 : 0;
                }
                return 1;
            });
    }

    // 临时图层
    tempLineGroup.selectAll(".temp-line")
        .attr("stroke-width", Math.min(Math.max(3 / k, 0.2), 0.03));
    tempLineGroup.selectAll(".temp-marker")
        .attr("r", Math.min(Math.max(0.2 / k, 0.2), 0.1));

    g.selectAll(".line-path")
        .attr("stroke-width", function(d) {
            let w = 1.8 / currentZoomK;
            w = Math.min(Math.max(w, 0.2), 0.5);
            return w;
        });
}

function scheduleStyleUpdate(k) {
    // 缩放事件频率很高，合并到下一帧只执行一次样式更新。
    pendingZoomK = k;
    if (!styleUpdatePending) {
        styleUpdatePending = true;
        requestAnimationFrame(() => {
            styleUpdatePending = false;
            applyStylesSmoothly(pendingZoomK);
        });
    }
}

function applyStylesSmoothly(k) {
    // ---- 以下所有计算与 updateStyles 完全一致 ----
    const baseWidth = 1.8;
    const baseRadius = 0.1;
    const highlightFactor = 0.5;
    const dimFactor = 0.4;
    // 历史模式加粗：那一档可能只有一根线，1px 压在底图上基本看不见
    const histBoost = historyMode ? 2.4 : 1;

    const scaledWidth = Math.min(Math.max(baseWidth / k, 0.8), 1);
    const scaledRadius = Math.min(Math.max(baseRadius / k, 0.1), 0.0);

    const isHighlight = (currentMode === 'highlight');
    const isRoute = (currentMode === 'route');

    // 线路样式（与原来完全一样）
    pathGroup.selectAll(".service-overlay path")
        .attr("opacity", d => isRoute || (isHighlight && d.groupKey !== currentHighlightGroupKey) ? 0.15 : 1);

    pathElements
        .attr("stroke-width", d => {
            if (isHighlight && d.groupKey === currentHighlightGroupKey) {
                return scaledWidth * highlightFactor * histBoost;
            } else if (isHighlight) {
                return scaledWidth * dimFactor * histBoost;
            } else {
                return scaledWidth * histBoost;
            }
        })
        .attr("opacity", d => {
            if (isHighlight && d.groupKey === currentHighlightGroupKey) {
                return 1;
            } else if (isHighlight) {
                return 0.15;
            } else if (isRoute) {
                return 0.15;
            } else {
                return 1;
            }
        });

    // 站点圆
    stationCircles.attr("r", scaledRadius);
    stationCircles.attr("opacity", d => {
        if (currentMode === 'all') {
            return d.isTransfer ? 1 : 0.5;
        }
        if (isHighlight) {
            const belongs = d.dirKeys.some(k => {
                const gk = dirKeyToGroupKey.get(k);
                return gk === currentHighlightGroupKey;
            });
            return belongs ? 1 : 0;
        }
        if (isRoute) {
            return routeStationNames.includes(d.name) ? 1 : 0;
        }
        return 1;
    });

    // 站点标签
    stationLabels.attr("opacity", d => {
        if (currentMode === 'all') {
            return d.isTransfer ? 1 : 0.2;
        }
        if (isRoute) {
            return routeStationNames.includes(d.name) ? 1 : 0;
        }
        if (isHighlight) {
            const belongs = d.dirKeys.some(k => {
                const gk = dirKeyToGroupKey.get(k);
                return gk === currentHighlightGroupKey;
            });
            return belongs ? 1 : 0;
        }
        return 1;
    });

    // 平台坐标圆圈随缩放调整大小
    if (platformCircles) {
        platformCircles
            .attr("r", Math.min(Math.max(0.2 / k, 0.05), 0.3))
            .attr("stroke-width", Math.min(Math.max(0.06 / k, 0.02), 0.1));
    }

    // 快车停靠站标记（空心环）随缩放调整，保持屏幕尺寸稳定
    if (expressStopCircles) {
        expressStopCircles
            .attr("r", Math.min(Math.max(0.25 / k, 0.05), 0.4))
            .attr("stroke-width", Math.min(Math.max(0.08 / k, 0.02), 0.15))
            .attr("opacity", d => {
                if (currentMode === 'all') return 1;
                if (isHighlight) {
                    const belongs = d.dirKeys.some(k => {
                        const gk = dirKeyToGroupKey.get(k);
                        return gk === currentHighlightGroupKey;
                    });
                    return belongs ? 1 : 0;
                }
                if (isRoute) {
                    return routeStationNames.includes(d.name) ? 1 : 0;
                }
                return 1;
            });
    }

    // 交路站点标记（虚线圆环）随缩放调整，保持屏幕尺寸稳定
    if (routingCircles) {
        routingCircles
            .attr("r", Math.min(Math.max(0.25 / k, 0.05), 0.4))
            .attr("stroke-width", Math.min(Math.max(0.06 / k, 0.02), 0.12))
            .attr("opacity", d => {
                if (currentMode === 'all') return 1;
                if (isHighlight) {
                    const belongs = d.dirKeys.some(k => {
                        const gk = dirKeyToGroupKey.get(k);
                        return gk === currentHighlightGroupKey;
                    });
                    return belongs ? 1 : 0;
                }
                if (isRoute) {
                    return routeStationNames.includes(d.name) ? 1 : 0;
                }
                return 1;
            });
    }

    // 临时图层
    tempLineGroup.selectAll(".temp-line")
        .attr("stroke-width", Math.min(Math.max(3 / k, 0.2), 0.1));
    tempLineGroup.selectAll(".temp-marker")
        .attr("r", Math.min(Math.max(0.2 / k, 0.2), 0.1));
}

function highlightLine(groupKey) {
    if (currentMode === 'highlight' && currentHighlightGroupKey === groupKey) {
        if (routeStationNames.length > 0) {
            setRouteMode();
        } else {
            setAllMode();
        }
        return;
    }

    currentMode = 'highlight';
    currentHighlightGroupKey = groupKey;
    tempLineGroup.selectAll("*").remove();

    const merged = mergedLines.find(m => m.displayName === groupKey);
    if (merged) {
        const points = merged.stationNames
            .map(name => {
                const found = stationData.find(d => d.name === name);
                return found ? { x: found.x, y: found.y } : null;
            })
            .filter(p => p !== null);
        if (points.length > 0) {
            zoomToPoints(points);
        }
    }

    updateStyles(currentZoomK);
}

function setAllMode() {
    currentMode = 'all';
    currentHighlightGroupKey = 'all';
    tempLineGroup.selectAll("*").remove();
    updateStyles(currentZoomK);
    zoomToPoints(null);
}

function setRouteMode() {
    if (routeStationNames.length > 0) {
        currentMode = 'route';
        currentHighlightGroupKey = 'all';
        drawTempLine(routeStationNames, true);
        updateStyles(currentZoomK);
    } else {
        setAllMode();
    }
}

function zoomToPoints(points) {
    let targetBounds;
    if (!points || points.length === 0) {
        targetBounds = globalBounds;
    } else {
        const xs = points.map(p => p.x);
        const ys = points.map(p => p.y);
        targetBounds = {
            minX: Math.min(...xs),
            maxX: Math.max(...xs),
            minY: Math.min(...ys),
            maxY: Math.max(...ys)
        };
    }
    if (!targetBounds) return;

    const { minX, maxX, minY, maxY } = targetBounds;
    const rangeX = maxX - minX || 1;
    const rangeY = maxY - minY || 1;
    const centerX = (minX + maxX) / 2;
    const centerY = (minY + maxY) / 2;

    const margin = 10;
    const w = window.innerWidth;
    const h = window.innerHeight;

    // 「看全图」有两种语义：
    //   - 有底图：回到 drawMap 的铺满视角（cover）。globalBounds 就等于绘制区，
    //     所以 max 算出来的倍率正好是 1，等价于不做缩放——四周不会重新留白；
    //   - 没底图：必须把整张线网装进视野（contain），否则边缘站点会被切掉。
    const cover = (!points || points.length === 0) && mapHasBasemap;
    const scaleX = (cover ? w : w - 2 * margin) / rangeX;
    const scaleY = (cover ? h : h - 2 * margin) / rangeY;
    const fitScale = cover ? Math.max(scaleX, scaleY) : Math.min(scaleX, scaleY, 10);

    const transform = d3.zoomIdentity
        .translate(w / 2 - centerX * fitScale, h / 2 - centerY * fitScale)
        .scale(fitScale);

    svg.transition().duration(500).call(zoomBehavior.transform, transform);
}

// ---------- 路径绘制（Android 调用） ----------
function drawTempLine(stationNames, isRestore = false) {
    // 临时路线独立于原始线路图层，清除时只需移除 tempLineGroup。
    if (!isRestore) {
        routeStationNames = stationNames.slice();
        currentMode = 'route';
        currentHighlightGroupKey = 'all';
        tempLineGroup.selectAll("*").remove();
    }

    const points = stationNames
        .map(name => {
            const found = stationData.find(d => d.name === name);
            if (!found) {
                console.warn(`站点 "${name}" 未找到`);
                return null;
            }
            return { x: found.x, y: found.y, name: found.name, dirKeys: found.dirKeys };
        })
        .filter(p => p !== null);

    if (points.length < 2) {
        console.warn('路径站点不足');
        if (!isRestore) {
            if (routeStationNames.length > 0) {
                routeStationNames = [];
                setAllMode();
            }
        }
        return;
    }

    if (!isRestore) {
        zoomToPoints(points.map(p => ({ x: p.x, y: p.y })));
    }

    const lineD = "M" + points.map(p => p.x + "," + p.y).join("L");
    tempLineGroup.append("path")
        .attr("d", lineD)
        .attr("class", "temp-line")
        .style("stroke", "#FF0000")
        .style("stroke-width", 0.1)
        .style("stroke-dasharray", "2,2")
        .style("fill", "none")
        .style("opacity", 0.9)
        .style("pointer-events", "none");

    points.forEach(p => {
        const isTransfer = p.dirKeys.length > 1;
        if (isTransfer) {
            tempLineGroup.append("circle")
                .attr("cx", p.x)
                .attr("cy", p.y)
                .attr("r", 0.2)
                .attr("class", "temp-marker")
                .style("fill", "#FF0000")
                .style("stroke", "#fff")
                .style("stroke-width", 0.1)
                .style("pointer-events", "none");
        }
    });

    updateStyles(currentZoomK);
}

function clearTempMode() {
    setAllMode();
}

// ---------- Android 注入接口 ----------
function loadDataFromAndroid(jsonData, mode, baseUrl) {
    // AndroidBridge 传入的值可能是对象，也可能是转义后的 JSON 字符串。
    // 第二个参数为显示模式：'future' = 未来模式，'now'（默认）= 现在模式。
    // 第三个参数为该 JSON 的地址，用来解析 basemap.dir（可选）。
    const controls = document.getElementById('map-controls');
    controls.hidden = true;
    if (baseUrl) mapBaseUrl = baseUrl;
    if (jsonData) {
        try {
            futureMode = (mode === 'future');
            let data = jsonData;
            if (typeof jsonData === 'string') {
                data = JSON.parse(jsonData);
            }
            console.log('数据解析成功，站点数:', Object.keys(data.stations).length, '模式:', futureMode ? '未来' : '现在');
            // 历史模式需要「现网全量」当底：坐标 stations[]、basemap、规范站序都从这里取。
            // 每次重绘只换 lines，不换这份底，所以退出历史模式能原样还原。
            historyBase = data;
            historyCfg = data.history || null;
            historyCanonCache = null;
            historyDates = [];
            historyIndex = -1;
            historyUpdateEntry();
            drawMap(data);
            controls.hidden = false;
            if (window.Android && window.Android.onMapReady) {
                window.Android.onMapReady();
            }
        } catch (e) {
            console.error('加载失败:', e);
            showMapLoadError();
        }
    } else {
        showMapLoadError();
    }
}

function showMapLoadError() {
    const container = document.getElementById('container');
    let status = document.getElementById('loading');
    if (!status) {
        status = document.createElement('div');
        status.id = 'loading';
        status.setAttribute('role', 'status');
        container.appendChild(status);
    }
    status.style.display = 'block';
    status.textContent = '无法加载地图，请返回并选择有效的地图文件。';
}

// 底图开关：记住上次选择，默认开
(function initBasemapToggle() {
    try {
        const saved = localStorage.getItem('map.basemap');
        if (saved === '0') basemapWanted = false;
    } catch (e) { /* WebView 关了 storage 就用默认值 */ }
    const btn = document.getElementById('basemap-toggle');
    if (btn) btn.addEventListener('click', basemapToggle);
})();


// ---------- 重绘后需要回放的视图状态 ----------
// 转屏 / 进出全屏都会触发 resize，drawMap() 会重建 svg、g 和所有图层，
// 已经画好的红色路线和线路高亮会一起消失（用户看到的就是「转一下屏路线就没了」）。
// 这里记下 Android 最近一次下达的绘制指令，重绘完成后原样再执行一遍。
let lastViewCommand = null;

// ---------- Android 调用的其他接口 ----------
function drawPathFromAndroid(stationNames) {
    // Android 已完成路径搜索，这里只负责将站点名映射到坐标并绘制红色覆盖线。
    console.log("drawPathFromAndroid 接收到:", stationNames);
    if (!stationNames || stationNames.length < 2) {
        console.warn('路径站点不足');
        return;
    }
    const points = stationNames
        .map(name => stationData.find(d => d.name.trim() === name.trim()))
        .filter(p => p !== undefined);

    if (points.length < 2) {
        console.warn('部分站点未找到，实际找到:', points.length);
        return;
    }

    currentMode = 'route';
    currentHighlightGroupKey = 'all';
    routeStationNames = stationNames.slice();
    // 记下这次绘制，供 resize 后回放
    lastViewCommand = { kind: 'path', stations: stationNames.slice() };

    if (tempLineGroup) tempLineGroup.selectAll("*").remove();

    let d = "M" + points.map(p => p.x + "," + p.y).join("L");

    tempLineGroup.append("path")
        .attr("d", d)
        .attr("class", "temp-line")
        .style("stroke", "#FF0000")
        .style("stroke-width", 0.5)
        .style("fill", "none")
        .style("opacity", 0.9)
        .style("pointer-events", "none");

    points.forEach(p => {
        const isTransfer = p.dirKeys && p.dirKeys.length > 1;
        tempLineGroup.append("circle")
            .attr("cx", p.x)
            .attr("cy", p.y)
            .attr("r", isTransfer ? 0.3 : 0.1)
            .attr("class", "temp-marker")
            .style("fill", isTransfer ? "#FF4500" : "#FF0000")
            .style("stroke", "#fff")
            .style("stroke-width", 0.3)
            .style("pointer-events", "none");
    });

    updateStyles(currentZoomK);
    window.__zoomToPoints(points);
}

function highlightLinesFromAndroid(lineIds) {
    // Java 侧传入线路 ID，前端转换成当前城市使用的 groupKey 后复用既有高亮逻辑。
    console.log("highlightLinesFromAndroid 接收到:", lineIds);
    if (!lineIds || lineIds.length === 0) {
        console.log("清除高亮");
        lastViewCommand = null;
        if (window.__setAllMode) {
            window.__setAllMode();
        }
        return;
    }
    if (!metroData) {
        console.warn("metroData 未初始化");
        return;
    }
    const lines = metroData.lines;
    const keyCity = metroData.key_city;
    const groupKeys = [];
    for (const id of lineIds) {
        const lineInfo = lines[id];
        if (!lineInfo) continue;
        const city = lineInfo.city || keyCity;
        const baseName = lineInfo.name || id;
        const groupKey = (city !== keyCity) ? city + baseName : baseName;
        groupKeys.push(groupKey);
        console.log("生成 groupKey:", groupKey);
    }
    if (groupKeys.length === 0) return;
    const firstGroupKey = groupKeys[0];
    console.log("调用 __highlightLine，参数:", firstGroupKey);
    // 记下这次高亮，供 resize 后回放
    lastViewCommand = { kind: 'lines', ids: lineIds.slice() };
    if (window.__highlightLine) {
        window.__highlightLine(firstGroupKey);
    }
}

function clearRouteFromAndroid() {
    lastViewCommand = null;
    window.__clearTempMode();
}

function zoomToStationsFromAndroid(stationNames) {
    const points = stationNames
        .map(name => stationData.find(d => d.name === name))
        .filter(p => p !== undefined)
        .map(p => ({ x: p.x, y: p.y }));
    if (points.length > 0) {
        window.__zoomToPoints(points);
    }
}

function zoomToLinesFromAndroid(lineIds) {
    // 线路缩放先收集该线路所有方向的站点，再交给统一的站点缩放函数计算边界。
    if (!metroData) return;
    const lines = metroData.lines;
    const allStations = new Set();
    for (const id of lineIds) {
        const lineInfo = lines[id];
        if (!lineInfo) continue;
        for (const dir of lineInfo.direction) {
            for (const st of dir.station) {
                allStations.add(st.name);
            }
        }
    }
    if (allStations.size > 0) {
        zoomToStationsFromAndroid(Array.from(allStations));
    }
}

function showErrorFromAndroid(msg) {
    alert('错误: ' + msg);
}

// ============================================================
//  信息面板（站点详情）
// ============================================================
function showStationInfo(name, dirKeys) {
    const panel = d3.select("#info-panel");
    const content = d3.select("#info-content");

    const lineMap = new Map();
    dirKeys.forEach(k => {
        const dir = rawDirections.find(d => d.key === k);
        if (dir) {
            if (!lineMap.has(dir.displayName)) {
                lineMap.set(dir.displayName, dir.color);
            }
        }
    });

    const sortedEntries = Array.from(lineMap.entries()).sort((a, b) => compareLineName(a[0], b[0]));

    let cardsHtml = '';
    sortedEntries.forEach(([displayName, color]) => {
        const textColor = getContrastTextColor(color);
        cardsHtml += `<span class="line-tag" style="background-color:${color}; color:${textColor};">${displayName}</span>`;
    });

    const count = sortedEntries.length;
    content.html(`
        <div><strong>${name}</strong></div>
        <div style="color:#666;font-size:12px;">途经线路 ${count} 条</div>
        <div class="line-tag-container">${cardsHtml}</div>
    `);
    panel.style("display", "block");
}

d3.select("#info-close").on("click", function() {
    d3.select("#info-panel").style("display", "none");
});

// ============================================================
//  窗口自适应
// ============================================================
let resizeTimer;
window.addEventListener('resize', () => {
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(() => {
        if (!metroData) return;
        // drawMap 会把 svg / 图层全部重建，路线和高亮随之消失，重绘后补一次
        drawMap(metroData);
        replayViewCommand();
    }, 250);
});

/**
 * 重绘后把 Android 最近一次下达的绘制指令补上。
 *
 * <p>触发场景：转屏、进出全屏、WebView 尺寸变化——这些都会让 drawMap() 重建图层。
 * 指令本身由 drawPathFromAndroid / highlightLinesFromAndroid 记录，
 * 这里只负责按类型再执行一遍，所以不会出现「状态越滚越多」。</p>
 */
function replayViewCommand() {
    const cmd = lastViewCommand;
    if (!cmd) return;
    if (cmd.kind === 'path' && cmd.stations && cmd.stations.length >= 2) {
        drawPathFromAndroid(cmd.stations);
    } else if (cmd.kind === 'lines' && cmd.ids && cmd.ids.length > 0) {
        highlightLinesFromAndroid(cmd.ids);
    }
}

// ============================================================
//  暴露全局函数供 Android 调用
// ============================================================
window.loadDataFromAndroid = loadDataFromAndroid;
window.drawPathFromAndroid = drawPathFromAndroid;
window.highlightLinesFromAndroid = highlightLinesFromAndroid;
window.clearRouteFromAndroid = clearRouteFromAndroid;
window.zoomToStationsFromAndroid = zoomToStationsFromAndroid;
window.zoomToLinesFromAndroid = zoomToLinesFromAndroid;
window.showErrorFromAndroid = showErrorFromAndroid;

console.log('地图 HTML 已加载，等待 Android 注入数据');
