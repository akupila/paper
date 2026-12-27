// Renders the menu pictures into data/menu at full internal resolution; scripts/pack_images.py makes the small versions. usage: node scripts/menu_shots.mjs [city] ; needs `pnpm dev` running
import puppeteer from 'puppeteer-core'
// evening view, morning view: the camera stands on the side away from the sun; yaw is set so the tower is on the centre line
const V = { nyc: ['560,230,-180,252.2,5,58', '-640,120,-150,103.2,9,58'], tokyo: ['330,95,300,312.4,14,58', '-330,95,-300,132,14,58'], paris: ['330,40,330,313.9,18,56', '-330,40,-330,136,18,56'], dubai: ['300,100,440,324,25,74', '-400,260,-400,136.1,17,74'], helsinki: ['405,40,470,343.07,8,58', '405,40,470,343.07,8,58'] }
const b = await puppeteer.launch({ executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true, protocolTimeout: 300000, args: ['--enable-unsafe-webgpu', '--use-angle=metal', '--hide-scrollbars'] })
for (const c in V) for (const w of ['rain', 'dusk', 'winter']) {
  if (process.argv[2] && process.argv[2] !== c) continue
  const p = await b.newPage(); await p.setViewport({ width: 800, height: 1700, deviceScaleFactor: 2 }); p.on('console', m => m.type() === 'error' && !/404/.test(m.text()) && console.log(m.text().slice(0, 300)))
  await p.goto(`http://localhost:5199/?city=${c}&weather=${w}&level=1&dpr=2`); await p.waitForFunction(() => window.__dbg?.frames() > 10, { timeout: 150000 })
  await p.evaluate(async v => {
    const d = window.__dbg; for (const id of ['ui', 'credit']) document.getElementById(id).style.display = 'none'
    d.look(v); d.renderer.setAnimationLoop(null); d.post.setScale(1); d.post.steps.value = 48; for (let i = 0; i < 140; i++) { d.frame(performance.now()); await d.renderer.backend.device.queue.onSubmittedWorkDone() }
  }, V[c][w === 'winter' ? 1 : 0])
  await p.screenshot({ path: `data/menu/${c}-${w}.jpg`, type: 'jpeg', quality: 90 }); console.log(c, w); await p.close()
}
await b.close()
