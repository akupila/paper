// Time spent in every GPU pass of a frame, from timestamp queries: node scripts/passes.mjs [level] (dev server must be running; PHONE=1 for the phone version, VIEW=x,y,z,yaw,pitch for another place)
import puppeteer from 'puppeteer-core'
const b = await puppeteer.launch({ executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true, protocolTimeout: 400000, args: ['--enable-unsafe-webgpu', '--enable-webgpu-developer-features', '--use-angle=metal', '--disable-gpu-vsync', '--disable-frame-rate-limit'] })
const p = await b.newPage(); await p.setViewport(process.env.PHONE ? { width: 402, height: 690, deviceScaleFactor: 2 } : { width: 1512, height: 982, deviceScaleFactor: 2 }); p.on('console', m => m.type() === 'error' && !/404/.test(m.text()) && console.log(m.text().slice(0, 400)))
await p.evaluateOnNewDocument(() => {
  const T = window.__gpu = { on: false, names: [], qs: null, tex: new WeakMap() }, cv = GPUTexture.prototype.createView; GPUTexture.prototype.createView = function (d) { const v = cv.call(this, d); T.tex.set(v, `${this.width}x${this.height} ${this.format}`); return v }
  for (const k of ['beginRenderPass', 'beginComputePass']) { const f = GPUCommandEncoder.prototype[k]; GPUCommandEncoder.prototype[k] = function (d = {}) {
    if (!T.on || T.names.length >= 1000) return f.call(this, d); const i = T.names.length; let n = 'compute ' + (d.label ?? '')
    if (k === 'beginRenderPass') { const c = [...(d.colorAttachments ?? [])].filter(Boolean); n = (c.length ? c.map(a => T.tex.get(a.view) ?? '?').join(' + ') : 'depth only ' + (T.tex.get(d.depthStencilAttachment?.view) ?? '')) }
    T.names.push(n); return f.call(this, { ...d, timestampWrites: { querySet: T.qs, beginningOfPassWriteIndex: i * 2, endOfPassWriteIndex: i * 2 + 1 } }) } }
})
await p.goto(`http://localhost:${process.env.PORT ?? 5199}/?city=${process.env.CITY ?? 'nyc'}&weather=${process.env.WEATHER ?? "rain"}&level=${process.argv[2] ?? 1}${process.env.PHONE ? '&phone=1&show=0' : ''}`); await p.waitForFunction(() => window.__dbg?.frames() > 20, { timeout: 150000 })
for (const [name, view] of process.env.VIEW ? [['view', process.env.VIEW]] : [['altitude', '-60,290,-40,290,-12'], ['street', '-65,3,-85,299,4']]) {
  const r = await p.evaluate(async view => {
    const d = window.__dbg, T = window.__gpu, dev = d.renderer.backend.device; if (!dev.features.has('timestamp-query')) return { err: 'no timestamp-query' }
    d.look(view); d.renderer.setAnimationLoop(null); T.qs ??= dev.createQuerySet({ type: 'timestamp', count: 2000 }); const rb = dev.createBuffer({ size: 16000, usage: 0x200 | 4 }), mb = dev.createBuffer({ size: 16000, usage: 9 }), sum = new Map(); let cpu = 0, wall = 0
    for (let i = 0; i < 45; i++) {
      T.on = i >= 25; T.names = []; const t = performance.now(); d.renderer._nodes.nodeFrame.update(); d.frame(t); const c = performance.now() - t; await dev.queue.onSubmittedWorkDone(); const w = performance.now() - t; if (!T.on) continue; T.on = false; cpu += c / 20; wall += w / 20
      const e = dev.createCommandEncoder(); e.resolveQuerySet(T.qs, 0, T.names.length * 2, rb, 0); e.copyBufferToBuffer(rb, 0, mb, 0, 16000); dev.queue.submit([e.finish()]); await mb.mapAsync(1); const q = new BigUint64Array(mb.getMappedRange().slice(0)); mb.unmap()
// passes overlap on tile-based GPUs, so a pass is charged only for the time by which it moves the finish line
      const seen = {}, L = T.names.map((n, k) => { seen[n] = (seen[n] ?? 0) + 1; return [`${n} #${seen[n]}`, Number(q[k * 2]), Number(q[k * 2 + 1])] }); let end = Math.min(...L.map(l => l[1])); const first = end
      for (const [key, , e1] of L.sort((a, b) => a[2] - b[2])) { sum.set(key, (sum.get(key) ?? 0) + Math.max(0, e1 - end) / 1e6 / 20); end = Math.max(end, e1) } sum.set('TOTAL', (sum.get('TOTAL') ?? 0) + (end - first) / 1e6 / 20)
    }
    return { cpu, wall, info: { calls: d.renderer.info.render.drawCalls, tris: d.renderer.info.render.triangles }, rows: [...sum].sort((a, b) => b[1] - a[1]) }
  }, view)
  if (r.err) { console.log(r.err); break }
  console.log(`\n== ${name}: frame ${r.wall.toFixed(1)} ms, CPU ${r.cpu.toFixed(1)} ms, ${JSON.stringify(r.info)}`); for (const [k, v] of r.rows.slice(0, 22)) console.log(v.toFixed(2).padStart(7), k)
}
await b.close()
