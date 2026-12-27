// Sharpness test: flies the camera along a fixed path at a fixed time step and photographs the last frame, in motion. node scripts/still.mjs out.png view [frames] [k=v url params ...]
// view: x,y,z,yaw,pitch,fov;speed forward m/s;turn deg/s   (CITY, WEATHER, PORT, W, H, DSF)
import puppeteer from 'puppeteer-core'
const [out, view, frames = '70', ...q] = process.argv.slice(2), [c, sp = '9', turn = '0'] = view.split(';')
const b = await puppeteer.launch({ executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true, protocolTimeout: 600000, args: ['--enable-unsafe-webgpu', '--use-angle=metal', '--hide-scrollbars'] })
const p = await b.newPage(); await p.setViewport({ width: +(process.env.W ?? 1920), height: +(process.env.H ?? 1080), deviceScaleFactor: +(process.env.DSF ?? 1) }); p.on('console', m => m.type() === 'error' && !/404/.test(m.text()) && console.log(m.text().slice(0, 600)))
await p.goto(`http://localhost:${process.env.PORT ?? 5199}/?city=${process.env.CITY ?? 'nyc'}&weather=${process.env.WEATHER ?? 'rain'}&${q.join('&')}`); await p.waitForFunction(() => window.__dbg?.frames() > 8, { timeout: 200000 })
if (process.env.JS) await p.evaluate(process.env.JS)
await p.evaluate(async (c, sp, turn, n) => {
  const d = window.__dbg, Q = d.renderer.backend.device.queue; d.renderer.setAnimationLoop(null); document.getElementById('ui').style.display = document.getElementById('shade').style.display = 'none'; const [x, y, z, yaw, pitch, fov] = c.split(',').map(Number); let t = performance.now(); d.clock?.(20, 1000)
  for (let i = 0; i < n; i++) { const s = (i - n) / 60, a = (yaw + turn * s) * Math.PI / 180, e = yaw * Math.PI / 180; d.look([x + Math.sin(e) * sp * s, y, z - Math.cos(e) * sp * s, a * 180 / Math.PI, pitch, fov || 61].join(',')); await new Promise(requestAnimationFrame); d.frame(t += 1000 / 60); await Q.onSubmittedWorkDone() }; await new Promise(r => setTimeout(r, 400))
}, c, +sp, +turn, +frames)
await p.screenshot({ path: out }); await b.close()
