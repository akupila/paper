// Memory of the game, on the GPU and in JavaScript, at its peak while loading and in flight: node scripts/memory.mjs [city:weather ...]  (dev server must be running)
// PHONE=1 imitates an iPhone (screen, touch, user agent), Q= adds url parameters, TOP= lists that many of the largest things
import puppeteer from 'puppeteer-core'
const b = await puppeteer.launch({ executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true, protocolTimeout: 600000, args: ['--enable-unsafe-webgpu', '--use-angle=metal', '--enable-precise-memory-info', '--js-flags=--expose-gc'] })
const phone = !!process.env.PHONE, MB = x => (x / 1048576).toFixed(0).padStart(5) + ' MB'
for (const cw of process.argv.slice(2).length ? process.argv.slice(2) : ['nyc:rain']) {
  const [city, weather] = cw.split(':'), p = await b.newPage(); p.on('pageerror', e => console.log('error', String(e).slice(0, 400))); p.on('console', m => m.type() === 'error' && !/404/.test(m.text()) && console.log(m.text().slice(0, 400)))
  if (phone) { await p.setUserAgent('Mozilla/5.0 (iPhone; CPU iPhone OS 26_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/26.0 Mobile/15E148 Safari/604.1'); await p.setViewport({ width: 852, height: 393, deviceScaleFactor: 3, isMobile: true, hasTouch: true, isLandscape: true }) } else await p.setViewport({ width: 1512, height: 945, deviceScaleFactor: 2 })
  await p.evaluateOnNewDocument(() => {
    const M = window.__mem = { gpu: 0, peak: 0, heap: 0, both: 0, fetched: 0, live: new Map(), steps: [] }, size = new WeakMap()
    const BPP = { r8unorm: 1, rg8unorm: 2, rgba8unorm: 4, 'rgba8unorm-srgb': 4, bgra8unorm: 4, r16float: 2, rg16float: 4, rgba16float: 8, r32float: 4, r32uint: 4, rg32float: 8, rgba32float: 16, depth32float: 4, depth24plus: 4, 'depth24plus-stencil8': 5, depth16unorm: 2, rg11b10ufloat: 4 }
    const add = (o, n, what) => { size.set(o, n); M.live.set(o, [n, what]); M.gpu += n; M.peak = Math.max(M.peak, M.gpu) }, drop = o => { if (M.live.delete(o)) M.gpu -= size.get(o) }
    const D = GPUDevice.prototype, cb = D.createBuffer, ct = D.createTexture; D.createBuffer = function (d) { const o = cb.call(this, d); add(o, d.size, `buffer ${d.label ?? ''} ${d.size}`); return o }
    D.createTexture = function (d) { const o = ct.call(this, d), s = d.size, w = s.width ?? s[0], h = s.height ?? s[1] ?? 1, l = s.depthOrArrayLayers ?? s[2] ?? 1; let n = 0; for (let m = 0; m < (d.mipLevelCount ?? 1); m++) n += Math.max(1, w >> m) * Math.max(1, h >> m) * (d.dimension === '3d' ? Math.max(1, l >> m) : l); add(o, n * (BPP[d.format] ?? (console.error('size of ' + d.format), 4)) * (d.sampleCount ?? 1), `texture ${w}x${h}x${l} ${d.format}${d.sampleCount > 1 ? ' x' + d.sampleCount : ''} ${d.label ?? ''}`); return o }
    for (const C of [GPUBuffer, GPUTexture]) { const f = C.prototype.destroy; C.prototype.destroy = function () { drop(this); return f.call(this) } }
    // JavaScript memory with array buffers: the garbage in between counts too, as it does on a phone
    setInterval(() => { const h = performance.memory.usedJSHeapSize; M.heap = Math.max(M.heap, h); M.both = Math.max(M.both, h + M.gpu); M.steps.push([Math.round(performance.now()), Math.round(h / 1e6), Math.round(M.gpu / 1e6), document.getElementById('msg')?.textContent.slice(0, 40)]) }, 50)
  })
  await p.goto(`http://localhost:${process.env.PORT ?? 5199}/?city=${city}&weather=${weather}&${process.env.Q ?? ''}`); await p.waitForFunction(() => window.__dbg?.frames() > 60, { timeout: 200000 })
  const r = await p.evaluate(async top => { const M = window.__mem, heapThen = M.heap; gc(); await new Promise(r => setTimeout(r, 500)); gc(); const s = await (performance.measureUserAgentSpecificMemory?.().catch(() => null)), G = new Map(); for (const [n, w] of M.live.values()) { const g = G.get(w) ?? [0, 0]; g[0] += n; g[1]++; G.set(w, g) } return { peak: M.peak, both: M.both, gpu: M.gpu, heapPeak: heapThen, heap: performance.memory.usedJSHeapSize, all: s?.bytes, bufs: [...M.live.values()].filter(v => v[1].startsWith('b')).reduce((a, v) => a + v[0], 0), top: [...G].sort((a, b) => b[1][0] - a[1][0]).slice(0, top), canvas: [d = document.querySelector('canvas').width, document.querySelector('canvas').height], steps: M.steps }; var d }, +(process.env.TOP ?? 0))
  const cdp = await p.createCDPSession(), ab = await cdp.send('Runtime.getHeapUsage')
  console.log(`\n${cw}${phone ? ' (phone)' : ''} canvas ${r.canvas}\n  graphics ${MB(r.gpu)} (buffers ${MB(r.bufs)}, textures ${MB(r.gpu - r.bufs)}), peak ${MB(r.peak)}\n  JavaScript ${MB(ab.usedSize)} + arrays ${MB(ab.backingStorageSize ?? 0)}, heap peak ${MB(r.heapPeak)}`)
  for (const [w, [n, k]] of r.top) console.log('  ', MB(n), k > 1 ? `${k} x` : '', w); if (process.env.STEPS) { let last = ''; for (const s of r.steps) if (s[3] !== last) { last = s[3]; console.log('  ', s.join('  ')) } }
  await p.close()
}
await b.close()
