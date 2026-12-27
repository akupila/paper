// True GPU cost: keeps three frames queued so the GPU stays at full clock, and counts what it gets through. node scripts/load.mjs [level] (CITY, WEATHER, PORT, W, H; JS runs first; VIEWS=name|view,...)
import puppeteer from 'puppeteer-core'
const b = await puppeteer.launch({ executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true, protocolTimeout: 400000, args: ['--enable-unsafe-webgpu', '--use-angle=metal', '--disable-gpu-vsync', '--disable-frame-rate-limit'] })
const p = await b.newPage(); await p.setViewport({ width: +(process.env.W ?? 1512), height: +(process.env.H ?? 945), deviceScaleFactor: 2 }); p.on('console', m => m.type() === 'error' && !/404/.test(m.text()) && console.log(m.text().slice(0, 300)))
await p.goto(`http://localhost:${process.env.PORT ?? 5199}/?city=${process.env.CITY ?? 'nyc'}&weather=${process.env.WEATHER ?? 'rain'}&level=${process.argv[2] ?? 2}${process.env.Q ?? ""}`); await p.waitForFunction(() => window.__dbg?.frames() > 20, { timeout: 200000 })
const tests = JSON.parse(process.env.TESTS ?? '[["all",""]]'), views = [['high', '-26,322,34,212,-8'], ['fly', '-60,250,-40,290,-14'], ['street', '-65,6,-85,299,4']], out = []
for (const [n, js] of tests) { const row = []
  for (const [, v] of views) row.push(await p.evaluate(async (v, js) => {
    const d = window.__dbg, Q = d.renderer.backend.device.queue; d.renderer.setAnimationLoop(null); d.look(v); const undo = js ? new Function('d', js)(d) : null, q = [], go = async n => { for (let i = 0; i < n; i++) { d.frame(performance.now()); q.push(Q.onSubmittedWorkDone()); if (q.length >= 3) await q.shift() } await Promise.all(q.splice(0)) }
    await go(90); const t = performance.now(); await go(150); const r = (performance.now() - t) / 150; undo?.(); return r }, v, js))
  out.push([n, ...row]); console.log(`${(process.env.CITY ?? 'nyc')} ${(process.env.WEATHER ?? 'rain')} ${n.padEnd(14)} ${row.map((r, i) => `${views[i][0]} ${r.toFixed(1)}`).join('   ')} ms`) }
await b.close()
