// Frame-by-frame record of a real flight: node scripts/flight.mjs [seconds] [level] (CITY, WEATHER; JS runs first; UNCAPPED=1 waits for the GPU every frame and reports its true cost)
import puppeteer from 'puppeteer-core'
const secs = +(process.argv[2] ?? 60), level = process.argv[3], un = !!process.env.UNCAPPED
const b = await puppeteer.launch({ executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true, protocolTimeout: 600000, args: ['--enable-unsafe-webgpu', '--use-angle=metal', '--js-flags=--expose-gc', ...(un ? ['--disable-gpu-vsync', '--disable-frame-rate-limit'] : [])] })
const p = await b.newPage(); await p.setViewport({ width: +(process.env.W ?? 1512), height: +(process.env.H ?? 945), deviceScaleFactor: 2 }); p.on('console', m => m.type() === 'error' && !/404/.test(m.text()) && console.log(m.text().slice(0, 300)))
await p.evaluateOnNewDocument(() => {
  const E = window.__ev = { pipe: 0, tex: 0, buf: 0, bytes: 0, submit: 0, pass: 0, bind: 0 }, hook = (P, k, f) => { const o = P.prototype[k]; P.prototype[k] = function (...a) { f(a); return o.apply(this, a) } }
  hook(GPUDevice, 'createRenderPipeline', () => E.pipe++); hook(GPUDevice, 'createRenderPipelineAsync', () => E.pipe++); hook(GPUDevice, 'createComputePipeline', () => E.pipe++); hook(GPUDevice, 'createTexture', () => E.tex++); hook(GPUDevice, 'createBuffer', () => E.buf++); hook(GPUDevice, 'createBindGroup', () => E.bind++)
  hook(GPUQueue, 'writeBuffer', a => { E.bytes += a[4] !== undefined ? a[4] * (a[2].BYTES_PER_ELEMENT ?? 1) : a[2].byteLength }); hook(GPUQueue, 'submit', () => E.submit++); hook(GPUCommandEncoder, 'beginRenderPass', () => E.pass++)
})
await p.goto(`http://localhost:${process.env.PORT ?? 5199}/?city=${process.env.CITY ?? 'nyc'}&weather=${process.env.WEATHER ?? 'rain'}${level !== undefined && level !== '' ? '&level=' + level : ''}${process.env.Q ?? ''}`); await p.waitForFunction(() => window.__dbg?.frames() > 20, { timeout: 200000 })
if (process.env.JS) await p.evaluate(process.env.JS)
const r = await p.evaluate(async (secs, un) => {
  const d = window.__dbg, E = window.__ev, Q = d.renderer.backend.device.queue, rows = []; let last = performance.now(), stop = false; const heap = () => performance.memory?.usedJSHeapSize ?? 0
  const step = d.tick && !un ? d.tick : d.frame; d.renderer.setAnimationLoop(null); const snap = () => ({ ...E })
  const one = (now) => { const a = snap(), t = performance.now(), h = heap(); step(now); const c = performance.now() - t, e = snap(), row = { dt: now - last, cpu: c, lvl: d.gov.level, y: d.fl.p.y, st: d.state(), gc: heap() < h - 1e6 }; for (const k in e) row[k] = e[k] - a[k]; last = now; rows.push(row); return row }
  d.launch(); const T0 = performance.now()
  // the plane may land early: throw it again
  const again = () => { if (d.state() === 'down') { d.title(); d.launch() } }
  if (un) { while (performance.now() - T0 < secs * 1000) { again(); const t = performance.now(), row = one(t); await Q.onSubmittedWorkDone(); row.gpu = performance.now() - t; await new Promise(r => setTimeout(r)) } }
  else await new Promise(done => { const f = now => { again(); one(now); performance.now() - T0 < secs * 1000 ? requestAnimationFrame(f) : done() }; requestAnimationFrame(f) })
  return rows
}, secs, un)
await b.close()
const pc = (a, q) => { const s = [...a].sort((x, y) => x - y); return s[Math.min(s.length - 1, Math.floor(s.length * q))].toFixed(1) }, line = (n, a) => console.log(n.padEnd(12), 'median', pc(a, 0.5).padStart(6), ' p95', pc(a, 0.95).padStart(6), ' p99', pc(a, 0.99).padStart(6), ' max', pc(a, 1).padStart(6)), R = r.slice(3)
console.log(`== ${process.env.CITY ?? 'nyc'} ${process.env.WEATHER ?? 'rain'}  ${R.length} frames, ${(1000 * R.length / R.reduce((a, x) => a + x.dt, 0)).toFixed(1)} fps`)
line(un ? 'whole frame' : 'interval', R.map(x => un ? x.gpu : x.dt)); line('cpu', R.map(x => x.cpu)); line('upload kB', R.map(x => x.bytes / 1024)); line('passes', R.map(x => x.pass)); line('submits', R.map(x => x.submit)); line('bind groups', R.map(x => x.bind))
const lv = {}; R.forEach(x => lv[x.lvl] = (lv[x.lvl] ?? 0) + 1); console.log('levels', JSON.stringify(lv), 'switches', R.filter((x, i) => i && x.lvl !== R[i - 1].lvl).length)
const bad = R.map((x, i) => ({ ...x, i })).filter(x => un ? x.gpu > 25 : x.dt > 25); console.log(`slow frames ${bad.length} (${(100 * bad.length / R.length).toFixed(1)}%)`)
if (un) for (const [a, c] of [[250, 999], [150, 250], [80, 150], [30, 80], [-5, 30]]) { const q = R.filter(x => x.y >= a && x.y < c); if (q.length > 10) line(`h ${a}-${c}`, q.map(x => x.gpu)) }
for (const x of bad.sort((a, b) => (un ? b.gpu - a.gpu : b.dt - a.dt)).slice(0, 14)) { const q = R[x.i - 1] ?? x; console.log(`  #${x.i} ${(un ? x.gpu : x.dt).toFixed(0)}ms cpu ${x.cpu.toFixed(1)} prev cpu ${q.cpu.toFixed(1)} lvl ${q.lvl}->${x.lvl} y ${x.y.toFixed(0)} ${x.st} | prev frame: pipelines ${q.pipe} textures ${q.tex} buffers ${q.buf} kB ${(q.bytes / 1024).toFixed(0)}${q.gc ? ' GC' : ''} | this: pipelines ${x.pipe} textures ${x.tex}${x.gc ? ' GC' : ''}`) }
