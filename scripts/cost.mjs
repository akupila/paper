import puppeteer from 'puppeteer-core'
// node scripts/cost.mjs city weather level view... (x,y,z,heading,pitch,fov): cost of groups of meshes from GPU timestamps, hidden and shown in turn; JS=... toggles something else (returns undo)
const [city, weather, level, ...views] = process.argv.slice(2), b = await puppeteer.launch({ executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true, protocolTimeout: 900000, args: ['--enable-unsafe-webgpu', '--enable-webgpu-developer-features', '--use-angle=metal', '--disable-gpu-vsync', '--disable-frame-rate-limit'] })
const p = await b.newPage(); await p.setViewport({ width: 1512, height: 945, deviceScaleFactor: 2 }); p.on('pageerror', e => console.log('PE', e.message.slice(0, 300)))
await p.evaluateOnNewDocument(() => {
  const T = window.__gpu = { on: false, names: [], qs: null }
  for (const k of ['beginRenderPass', 'beginComputePass']) { const f = GPUCommandEncoder.prototype[k]; GPUCommandEncoder.prototype[k] = function (d = {}) { if (!T.on || T.names.length >= 200) return f.call(this, d); const i = T.names.length, c = [...(d.colorAttachments ?? [])].filter(Boolean); T.names.push(c.length === 2 ? 'main' : k[5] === 'C' ? 'compute' : 'post'); return f.call(this, { ...d, timestampWrites: { querySet: T.qs, beginningOfPassWriteIndex: i * 2, endOfPassWriteIndex: i * 2 + 1 } }) } }
})
await p.goto(`http://localhost:${process.env.PORT ?? 5199}/?city=${city}&weather=${weather}&level=${level}`); await p.waitForFunction(() => window.__dbg?.frames() > 20, { timeout: 200000 })
for (const v of views) console.log('==', city, weather, 'level', level, v, '\n' + await p.evaluate(async (v, JS) => {
  const d = window.__dbg, T = window.__gpu, dev = d.renderer.backend.device, Q = dev.queue; d.look(v); d.renderer.setAnimationLoop(null); T.qs ??= dev.createQuerySet({ type: 'timestamp', count: 400 }); const rb = dev.createBuffer({ size: 3200, usage: 0x200 | 4 }), mb = dev.createBuffer({ size: 3200, usage: 9 })
  const med = a => a.sort((x, y) => x - y)[a.length >> 1]
  // two frames are always in flight, so the GPU never idles and keeps its full clock
  const SL = [0, 1, 2].map(() => ({ qs: dev.createQuerySet({ type: 'timestamp', count: 400 }), rb: dev.createBuffer({ size: 3200, usage: 0x200 | 4 }), mb: dev.createBuffer({ size: 3200, usage: 9 }), done: null }))
  let turn = 0; const run = async (n, skip = 5) => { const A = [], B = [], W = []; let last = performance.now()
    const one = async (s, names, keep) => { await s.mb.mapAsync(1); const q = new BigUint64Array(s.mb.getMappedRange().slice(0)); s.mb.unmap(); if (!keep) return; let lo = q[0], hi = 0n, m = 0; names.forEach((x, k) => { if (q[k * 2] < lo) lo = q[k * 2]; if (q[k * 2 + 1] > hi) hi = q[k * 2 + 1]; if (x === 'main') m += Number(q[k * 2 + 1] - q[k * 2]) / 1e6 }); A.push(m); B.push(Number(hi - lo) / 1e6) }
    for (let i = 0; i < n + skip; i++) { const s = SL[turn++ % 3]; await s.done; const now = performance.now(); if (i > skip) W.push(now - last); last = now; T.qs = s.qs; T.on = true; T.names = []; d.renderer._nodes.nodeFrame.update(); d.frame(performance.now()); T.on = false; const names = T.names, e = dev.createCommandEncoder(); e.resolveQuerySet(s.qs, 0, names.length * 2, s.rb, 0); e.copyBufferToBuffer(s.rb, 0, s.mb, 0, 3200); Q.submit([e.finish()]); s.done = one(s, names, i >= skip) }
    await Promise.all(SL.map(s => s.done)); return [med(A), med(B), med(W)] }
  await run(120); const G = {}, ord = { 0: 'buildings', 2: 'ground', 3: 'far buildings', 4: 'far ground', 5: 'water' }, add = (root, tag) => root.traverse(o => { if (o.isMesh || o.isPoints) { const n = tag + (o.name || (ord[o.renderOrder] ?? 'other') + (o.geometry?.isInstancedBufferGeometry ? ' inst' : '')); (G[n] ??= []).push(o) } }); add(d.scene, ''); add(d.motes.scene, 'mote ')
  const hide = L => { const U = L.map(o => { let was = o.visible; Object.defineProperty(o, 'visible', { configurable: true, get: () => false, set: v => { was = v } }); return () => { delete o.visible; o.visible = was } }); return () => U.forEach(f => f()) }
  const base = await run(80), R = [], tests = JS ? Object.entries(new Function('d', 'return ' + JS)(d)) : Object.entries(G).filter(([, L]) => L.some(o => o.visible)).map(([n, L]) => [`${n} x${L.length}`, () => hide(L)])
  for (const [n, f] of tests) { let a = 0, c = 0, a2 = 0, c2 = 0; for (let k = 0; k < 3; k++) { let r = await run(16); a += r[0]; a2 += r[1]; const un = f(); r = await run(16); c += r[0]; c2 += r[1]; un() } R.push([(a - c) / 3, (a2 - c2) / 3, n]) }
  R.sort((a, b) => b[0] - a[0]); return `main pass ${base[0].toFixed(2)} ms, GPU ${base[1].toFixed(2)} ms, one frame every ${base[2].toFixed(2)} ms\n` + R.slice(0, 16).map(r => `  main ${r[0].toFixed(2)}  gpu ${r[1].toFixed(2)}  ${r[2]}`).join('\n')
}, v, process.env.JS ?? ''))
await Promise.race([b.close(), new Promise(r => setTimeout(r, 4000))]); b.process()?.kill('SIGKILL'); process.exit(0)
