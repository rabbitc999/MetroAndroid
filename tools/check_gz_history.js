// 离线复现 history.js 的推导逻辑，验证广州 2/8 号线历史档位的连接性
const fs = require('fs');
const data = JSON.parse(fs.readFileSync('app/src/main/assets/map/广州地铁.json', 'utf-8'));
const h = data.history;

// ---- historyCanonNames ----
function canonNames(key) {
    const def = h.lines && h.lines[key];
    if (def) return (def.stations || []).slice();
    const line = data.lines[key];
    if (line && line.direction && line.direction.length) {
        const want = (h.canon || {})[key];
        const dir = line.direction.find(d => d.id === want)
            || line.direction.reduce((a, b) => b.station.length > a.station.length ? b : a, line.direction[0]);
        return dir ? dir.station.map(s => s.name) : [];
    }
    return [];
}

// ---- historySplitSegments（与 history.js 一致） ----
function splitSegments(names, idxOf, loop, canon, futureOpen, noThrough) {
    const segs = [];
    let cur = [names[0]];
    for (let i = 1; i < names.length; i++) {
        const a = idxOf.get(names[i - 1]), b = idxOf.get(names[i]);
        const gap = b - a;
        if (noThrough.has(names[i]) && !noThrough.has(names[i - 1])) {
            segs.push(cur); cur = [names[i]]; continue;
        }
        const mids = canon.slice(a + 1, b);
        if (gap > 0 && (gap === 1 || (mids.length > 0 && mids.every(m => futureOpen.has(m))))) {
            cur.push(names[i]);
        } else {
            segs.push(cur); cur = [names[i]];
        }
    }
    segs.push(cur);
    return segs;
}

function derive(iso) {
    const state = new Map();
    const get = k => {
        if (!state.has(k)) state.set(k, { name: null, open: new Set(), status: new Map(), noThrough: new Set() });
        return state.get(k);
    };
    const range = (st, names, from, to) => {
        const i0 = names.indexOf(from), i1 = names.indexOf(to);
        if (i0 < 0 || i1 < 0) return false;
        for (let i = Math.min(i0, i1); i <= Math.max(i0, i1); i++) st.open.add(names[i]);
        return true;
    };
    const errors = [];
    for (const op of h.ops) {
        if (op.date > iso) break;
        const k = op.line, st = get(k), names = canonNames(k);
        switch (op.op) {
            case 'create': case 'open':
                if (!range(st, names, op.from, op.to)) errors.push(`${iso} ${k} ${op.op} ${op.from}→${op.to} 区间不在 canon`);
                break;
            case 'close': {
                if (!range2del(st, names, op.from, op.to)) errors.push(`${iso} ${k} close ${op.from}→${op.to} 区间不在 canon`);
                break;
            }
            case 'station_status':
                st.open.add(op.station);
                if (op.status === 'operating') st.status.delete(op.station); else st.status.set(op.station, op.status);
                if (op.through === false) st.noThrough.add(op.station); else st.noThrough.delete(op.station);
                break;
            case 'rename': st.name = op.name; break;
            case 'merge': {
                const src = state.get(k);
                if (op.into) {
                    const dst = get(op.into);
                    src.open.forEach(n => dst.open.add(n));
                }
                state.delete(k);
                break;
            }
        }
    }
    // futureOpen
    const futureOpen = new Set();
    for (const op of h.ops) {
        if (op.date <= iso) continue;
        if (op.op === 'create' || op.op === 'open') {
            const nm = canonNames(op.line);
            const j0 = nm.indexOf(op.from), j1 = nm.indexOf(op.to);
            if (j0 >= 0 && j1 >= 0)
                for (let j = Math.min(j0, j1); j <= Math.max(j0, j1); j++) futureOpen.add(nm[j]);
        } else if (op.op === 'station_status' && op.through !== false) {
            futureOpen.add(op.station);
        }
    }
    const out = {};
    for (const [k, st] of state) {
        const canon = canonNames(k);
        if (!canon.length) continue;
        const idxOf = new Map(canon.map((n, i) => [n, i]));
        const picked = canon.filter(n => st.open.has(n));
        if (!picked.length) continue;
        const segs = splitSegments(picked, idxOf, false, canon, futureOpen, st.noThrough);
        out[k] = segs.map(s => s.join('-'));
    }
    return { out, errors };
}

function range2del(st, names, from, to) {
    const i0 = names.indexOf(from), i1 = names.indexOf(to);
    if (i0 < 0 || i1 < 0) return false;
    for (let i = Math.min(i0, i1); i <= Math.max(i0, i1); i++) st.open.delete(names[i]);
    return true;
}

for (const iso of ['2003-01-01', '2004-01-01', '2006-01-01', '2010-10-01', '2011-01-01', '2020-12-01']) {
    const { out, errors } = derive(iso);
    console.log(`\n===== ${iso} =====`);
    if (errors.length) console.log('ERR:', errors);
    for (const k of Object.keys(out)) {
        console.log(k, JSON.stringify(out[k]).slice(0, 220));
    }
}
