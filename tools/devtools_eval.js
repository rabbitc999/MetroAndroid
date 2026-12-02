// 临时调试脚本：通过 Chrome DevTools Protocol 读取 WebView 内部状态
// 用法: node tools/devtools_eval.js "<expression>"
//       node tools/devtools_eval.js --file tools/out/expr.txt
const fs = require('fs');
const port = 9222;

async function main() {
    let expr;
    if (process.argv[2] === '--file') {
        expr = fs.readFileSync(process.argv[3], 'utf-8');
    } else {
        expr = process.argv[2] || 'document.title';
    }
    const pages = await (await fetch(`http://127.0.0.1:${port}/json`)).json();
    // 取可见的全屏页面（第一个 attached 且 visible）
    const page = pages.find(p => p.type === 'page') || pages[0];
    const ws = new WebSocket(page.webSocketDebuggerUrl);
    const result = await new Promise((resolve, reject) => {
        const timer = setTimeout(() => reject(new Error('timeout')), 10000);
        ws.onopen = () => {
            ws.send(JSON.stringify({
                id: 1,
                method: 'Runtime.evaluate',
                params: { expression: expr, returnByValue: true }
            }));
        };
        ws.onmessage = ev => {
            const msg = JSON.parse(ev.data);
            if (msg.id === 1) { clearTimeout(timer); resolve(msg.result); }
        };
        ws.onerror = e => { clearTimeout(timer); reject(e); };
    });
    console.log(JSON.stringify(result, null, 2));
    ws.close();
    process.exit(0);
}
main().catch(e => { console.error('ERROR:', e.message); process.exit(1); });
