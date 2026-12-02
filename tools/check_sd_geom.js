// 离线复现 map.js section 12 的插值逻辑，定位机场线东侧回钩
// 用法: node tools/check_sd_geom.js
const fs = require('fs');

const data = JSON.parse(fs.readFileSync('app/src/main/assets/map/北京地铁.json', 'utf-8'));

// ---- 从 WebView 实测反推线性投影（T2/T3 两点标定） ----
// T2 px (276.82,198.83) lon 116.587134 lat 40.078013
// T3 px (303.97,230.42) lon 116.609692 lat 40.051759
const SX = (303.9680206597404 - 276.82077062391295) / (116.609692 - 116.587134);
const SY = (230.22188213105807 - 198.62670957848306) / (40.051759 - 40.078013);
// 注意标签 y 是站点 y 减 labelBaseSize，站点圆 y ≈ 标签 y + offset；先按比例算，再校验
const X = lon => 276.82077062391295 + (lon - 116.587134) * SX;
const Y = lat => 198.82670957848306 + (lat - 40.078013) * SY;

// stationNames 里的站 -> 坐标
const stations = {};
for (const s of data.stations) stations[s.name] = s;

// ---- directionTangents / hermiteSample（与 map.js 完全一致） ----
function directionTangents(pts, isLoop) {
    const n = pts.length;
    const m = new Array(n);
    if (n < 2) return m;
    if (n === 2) {
        const vx = pts[1].x - pts[0].x, vy = pts[1].y - pts[0].y;
        m[0] = { x: vx, y: vy };
        m[1] = { x: vx, y: vy };
        return m;
    }
    const at = i => isLoop ? pts[(i + n) % n] : pts[Math.max(0, Math.min(n - 1, i))];
    for (let i = 0; i < n; i++) {
        const prev = at(i - 1), next = at(i + 1);
        m[i] = { x: (next.x - prev.x) / 2, y: (next.y - prev.y) / 2 };
    }
    if (!isLoop) {
        m[0] = { x: pts[1].x - pts[0].x, y: pts[1].y - pts[0].y };
        m[n - 1] = { x: pts[n - 1].x - pts[n - 2].x, y: pts[n - 1].y - pts[n - 2].y };
    }
    return m;
}
function hermiteSample(A, B, ma, mb, seg) {
    const out = [];
    for (let j = 0; j <= seg; j++) {
        const t = j / seg, t2 = t * t, t3 = t2 * t;
        const h00 = 2 * t3 - 3 * t2 + 1;
        const h10 = t3 - 2 * t2 + t;
        const h01 = -2 * t3 + 3 * t2;
        const h11 = t3 - t2;
        out.push([
            h00 * A.x + h10 * ma.x + h01 * B.x + h11 * mb.x,
            h00 * A.y + h10 * ma.y + h01 * B.y + h11 * mb.y
        ]);
    }
    return out;
}

// ---- section 12.0 waypoints ----
const line = Object.values(data.lines).find(l => l.id === 'SD' || /机场线/.test(l.name || ''));
const dirs = line.direction;
const SEG_SAMPLES = 10;

const dirsByLine = new Map([['SD', dirs]]);
const dirWaypoints = new Map();
dirsByLine.forEach(ds => {
    const withWp = ds.filter(d => d.waypoints && d.waypoints.length);
    withWp.forEach(src => {
        const names = src.station.map(s => s.name);
        const plans = [];
        (src.waypoints || []).forEach(wp => {
            if (!wp || !wp.after || !Array.isArray(wp.points)) return;
            const i = names.indexOf(wp.after);
            if (i < 0 || i + 1 >= names.length) return;
            const pts = wp.points.filter(p => Array.isArray(p) && p.length >= 2);
            if (pts.length === 0) return;
            plans.push({
                afterIdx: i,
                pts: pts.map(p => ({ x: X(p[0]), y: Y(p[1]) })),
                names: pts.map(p => '__wp_' + 'SD' + '_' + Math.round(X(p[0]) * 100) + '_' + Math.round(Y(p[1]) * 100))
            });
        });
        if (!plans.length) return;
        dirWaypoints.set(src.id, plans);
        ds.forEach(other => {
            if (other === src || (other.waypoints && other.waypoints.length)) return;
            const rn = other.station.map(s => s.name);
            if (rn.length !== names.length) return;
            let isRev = true;
            for (let k = 0; k < rn.length; k++) if (rn[k] !== names[names.length - 1 - k]) { isRev = false; break; }
            if (!isRev) return;
            dirWaypoints.set(other.id, plans.map(pl => ({
                afterIdx: rn.length - 2 - pl.afterIdx,
                pts: pl.pts.slice().reverse(),
                names: pl.names.slice().reverse()
            })));
        });
    });
});

// ---- section 12.1 entries ----
const dirGeom = [];
for (const dir of dirs) {
    const stationNames = dir.station.map(s => s.name);
    const wps = dirWaypoints.get(dir.id) || [];
    const entries = [];
    for (let i = 0; i < stationNames.length; i++) {
        const st = stations[stationNames[i]];
        if (!st) continue;
        entries.push({ name: stationNames[i], x: X(st.lon), y: Y(st.lat), station: true });
        const wp = wps.find(w => w.afterIdx === i);
        if (wp) wp.pts.forEach((p, j) => entries.push({ name: wp.names[j], x: p.x, y: p.y, station: false }));
    }
    dirGeom.push({ id: dir.id, entries, tangents: directionTangents(entries, false) });
    console.log(`\n=== ${dir.id} entries ===`);
    entries.forEach((e, i) => console.log(`  [${i}] ${e.station ? 'S' : 'w'} ${e.name} (${e.x.toFixed(1)},${e.y.toFixed(1)})  m=(${e.tangents ? e.tangents[i].x.toFixed(1) : '?'},${e.tangents ? e.tangents[i].y.toFixed(1) : '?'})`));
}

// ---- section 12.2 segCache ----
const segCache = new Map();
dirGeom.forEach(g => {
    const { entries, tangents } = g;
    const n = entries.length;
    const pairs = [];
    for (let i = 0; i < n - 1; i++) pairs.push([entries[i], entries[i + 1], tangents[i], tangents[i + 1]]);
    pairs.forEach(p => {
        const A = p[0], B = p[1], ma = p[2], mb = p[3];
        if (A.name === B.name) return;
        const key = A.name < B.name ? A.name + '|' + B.name : B.name + '|' + A.name;
        let e = segCache.get(key);
        if (!e) { e = { count: 0, maS: [0, 0], mbS: [0, 0], A: null, B: null }; segCache.set(key, e); }
        let PA, PB, maC, mbC;
        if (A.name < B.name) { PA = A; PB = B; maC = ma; mbC = mb; }
        else { PA = B; PB = A; maC = { x: -mb.x, y: -mb.y }; mbC = { x: -ma.x, y: -ma.y }; }
        if (!e.A) { e.A = PA; e.B = PB; }
        e.count++;
        e.maS[0] += maC.x; e.maS[1] += maC.y;
        e.mbS[0] += mbC.x; e.mbS[1] += mbC.y;
    });
});
segCache.forEach(e => {
    e.samples = hermiteSample(e.A, e.B,
        { x: e.maS[0] / e.count, y: e.maS[1] / e.count },
        { x: e.mbS[0] / e.count, y: e.mbS[1] / e.count }, SEG_SAMPLES);
});

console.log('\n=== segCache pairs ===');
segCache.forEach((e, k) => {
    const maxX = Math.max(...e.samples.map(s => s[0]));
    console.log(`${k}  count=${e.count}  A=${e.A.name} B=${e.B.name}  ma=(${(e.maS[0]/e.count).toFixed(1)},${(e.maS[1]/e.count).toFixed(1)}) mb=(${(e.mbS[0]/e.count).toFixed(1)},${(e.mbS[1]/e.count).toFixed(1)})  maxX=${maxX.toFixed(1)}`);
});

// ---- 拼接 SD_0 全路径 ----
function segSamplesFor(A, B) {
    const key = A.name < B.name ? A.name + '|' + B.name : B.name + '|' + A.name;
    const e = segCache.get(key);
    if (!e) return null;
    return (A.name < B.name) ? e.samples : e.samples.slice().reverse();
}
const g = dirGeom[0];
const { entries } = g;
const flat = [];
for (let i = 0; i < entries.length - 1; i++) {
    const s = segSamplesFor(entries[i], entries[i + 1]);
    if (!s) continue;
    if (flat.length === 0) flat.push(...s); else flat.push(...s.slice(1));
}
let maxX = -1e9, maxIdx = 0;
flat.forEach((p, i) => { if (p[0] > maxX) { maxX = p[0]; maxIdx = i; } });
console.log(`\n=== SD_0 path: ${flat.length} pts, maxX=${maxX.toFixed(1)} at idx ${maxIdx} ===`);
console.log('around maxX:', JSON.stringify(flat.slice(Math.max(0, maxIdx - 3), maxIdx + 4).map(p => p.map(v => +v.toFixed(1)))));
// T3 站坐标
console.log('T3 px:', X(stations['3号航站楼'].lon).toFixed(1), Y(stations['3号航站楼'].lat).toFixed(1));
console.log('J  px:', X(116.6005).toFixed(1), Y(40.0540).toFixed(1));
