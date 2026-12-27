// Renders named viewpoints in headless Chrome. usage: node scripts/shot.mjs outDir name=x,y,z,yaw,pitch[,fov] ... [--q=extra=params] [--size=1600x900] [--frames=90]
import puppeteer from 'puppeteer-core'
const a = process.argv.slice(2), out = a.shift(), opt = k => a.find(s => s.startsWith(`--${k}=`))?.slice(k.length + 3)
const [w, h] = (opt('size') ?? '1600x900').split('x').map(Number), frames = +(opt('frames') ?? 90)
const b = await puppeteer.launch({ executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true, protocolTimeout: 240000, args: ['--enable-unsafe-webgpu', '--use-angle=metal', `--window-size=${w},${h}`, '--hide-scrollbars'] })
const p = await b.newPage(); await p.setViewport({ width: w, height: h, deviceScaleFactor: +(opt('dsf') ?? 1) })
const seen = new Map(); p.on('console', m => { const t = m.text().slice(0, 1800); if (!/vite|DevTools/.test(t)) { seen.set(t, (seen.get(t) ?? 0) + 1); if (seen.get(t) === 1 && seen.size < 14) console.log(`[${m.type()}]`, t) } }); p.on('pageerror', e => console.log('[pageerror]', String(e.stack ?? e).slice(0, 1500)))
await p.goto(`http://localhost:${process.env.PORT ?? 5199}/?city=${process.env.CITY ?? 'nyc'}&weather=${process.env.WEATHER ?? "rain"}&dpr=${opt('dsf') ?? 1}&${opt('q') ?? ''}`)
try { await p.waitForFunction(() => window.__dbg?.frames() > 5 || /failed|needs|No Web/.test(document.getElementById('msg').textContent), { timeout: 150000 }) } catch { console.log('TIMEOUT', await p.evaluate(() => document.getElementById('msg').textContent)) }
console.log(await p.evaluate(() => window.__dbg?.log?.join(' | ') ?? document.getElementById('msg').textContent))
const js = opt('js'); if (js) await p.evaluate(js)
if (await p.evaluate(() => !!window.__dbg)) for (const v of a.filter(s => !s.startsWith('--'))) {
  const [n, c] = v.split('='), r = await p.evaluate(async (c, f) => { const d = window.__dbg; if (c) { d.look(c); document.getElementById('ui').style.display = 'none' } const s = d.frames(), t = performance.now(); while (d.frames() < s + f) await new Promise(r => setTimeout(r, 10)); return ((performance.now() - t) / f).toFixed(1) + ' ms/frame' }, c, frames)
  await p.screenshot({ path: `${out}/${n}.png` }); console.log(n, r)
}
const fly = opt('fly'); if (fly) { await p.evaluate(() => { document.getElementById('ui').style.display = 'none'; const d = window.__dbg; d.chase(); d.title(); d.release() })
  let i = 0; for (const leg of fly.split(',')) { const [s, k = ''] = leg.split(':'); const r = await p.evaluate(async (s, k) => { const d = window.__dbg; d.keys.clear(); for (const c of k) d.keys.add({ L: 'ArrowLeft', R: 'ArrowRight', U: 'ArrowUp', D: 'ArrowDown' }[c]); const n = d.frames(), t = performance.now(); while (d.frames() < n + s * 60) await new Promise(r => setTimeout(r, 5)); const f = d.fl, v = x => x.toFixed(1); return `t=${v(f.time)} pos=${v(f.p.x)},${v(f.p.y)},${v(f.p.z)} speed=${v(f.v.length())} air=${v(f.air.length())} climb=${v(f.v.y)} alpha=${v(f.alpha * 57)} wind=${v(f.wind.x)},${v(f.wind.y)},${v(f.wind.z)} hit=${f.lastHit}@${v(f.hitAt)} ${d.state()} | ${((performance.now() - t) / s / 60).toFixed(1)}ms gpu ${v(d.gov.gpu)} ${d.gov.info.name}` }, +s, k); await p.screenshot({ path: `${out}/fly${i}.png` }); console.log(`fly${i++} [${k}]`, r) } }
await b.close()
