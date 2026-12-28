// Renders the menu pictures into data/menu at full internal resolution; scripts/pack_images.py makes the small versions. usage: node scripts/menu_shots.mjs [city|all] [tall|wide] ; needs `pnpm dev` running
import puppeteer from 'puppeteer-core'
// Tall ones, for cities side by side. x,y,z,yaw,pitch,fov for the evenings and for the morning: the camera stands on the side away from the sun; yaw is set so the tower is on the centre line
const TALL = { nyc: ['560,230,-180,252.2,5,58', '-640,120,-150,103.2,9,58'], tokyo: ['330,95,300,312.4,14,58', '-330,95,-300,132,14,58'], paris: ['330,40,330,313.9,18,56', '-330,40,-330,136,18,56'], dubai: ['300,100,440,324,25,74', '-400,260,-400,136.1,17,74'], helsinki: ['405,40,470,343.07,8,58', '405,40,470,343.07,8,58'] }
// Wide ones, for upright phones, where the cities lie on top of each other: the whole city from afar, in clearer air. Camera, the point it looks at, field of view, and how many degrees it turns left of that point: the name stands at the left.
// A city that isn't chosen shows only the middle third of its picture, so that is where the skyline goes.
const WIDE = {
  nyc: { rain: [-1700, 170, 900, 0, 170, 0, 36, -1], dusk: [2300, 220, 1500, 0, 170, 0, 38, 5], winter: [2300, 220, 1500, 0, 170, 0, 38, 5] },
  tokyo: { rain: [-650, 220, 420, 0, 160, 0, 42, 5], dusk: [720, 190, 330, 0, 150, 0, 42, 5], winter: [720, 190, 330, 0, 150, 0, 42, 5] },
  paris: { rain: [1000, 200, 920, 0, 120, 0, 38, 5], dusk: [1000, 200, 920, 0, 120, 0, 38, 5], winter: [1000, 200, 920, 0, 120, 0, 38, 5] },
  dubai: { rain: [1300, 420, 1500, 0, 350, 0, 42, 5], dusk: [1300, 420, 1500, 0, 350, 0, 42, 5], winter: [-1500, 420, -1000, 0, 350, 0, 42, 5] },
  helsinki: { rain: [740, 75, 790, 349, 48, 286, 34, 5], dusk: [740, 75, 790, 349, 48, 286, 34, 5], winter: [-40, 95, 90, 349, 50, 286, 40, 5] },
}
const aim = ([x, y, z, tx, ty, tz, fov, left]) => { const dx = tx - x, dz = tz - z, deg = 180 / Math.PI; return [x, y, z, Math.atan2(dx, -dz) * deg - left, Math.atan2(ty - y, Math.hypot(dx, dz)) * deg, fov].join(',') }
const [only = 'all', shape] = process.argv.slice(2)
const b = await puppeteer.launch({ executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true, protocolTimeout: 300000, args: ['--enable-unsafe-webgpu', '--use-angle=metal', '--hide-scrollbars'] })
for (const kind of ['tall', 'wide']) for (const c in TALL) for (const w of ['rain', 'dusk', 'winter']) {
  if (shape && shape !== kind || only !== 'all' && only !== c) continue
  const wide = kind === 'wide', p = await b.newPage(); await p.setViewport({ ...(wide ? { width: 820, height: 546 } : { width: 800, height: 1700 }), deviceScaleFactor: 2 }); p.on('console', m => m.type() === 'error' && !/404/.test(m.text()) && console.log(m.text().slice(0, 300)))
  await p.goto(`http://localhost:5199/?city=${c}&weather=${w}&level=1&dpr=2`); await p.waitForFunction(() => window.__dbg?.frames() > 10, { timeout: 150000 })
  await p.evaluate(async (v, wide) => {
    const d = window.__dbg; for (const id of ['ui', 'credit', 'shade']) document.getElementById(id).style.display = 'none'
    d.look(v); d.renderer.setAnimationLoop(null); d.post.setScale(1); d.post.steps.value = 48; if (wide) { d.motes.scene.visible = false; d.post.hazeK.value *= 0.45; d.post.veilK.value *= 0.5 }
    for (let i = 0; i < 140; i++) { d.frame(performance.now()); await d.renderer.backend.device.queue.onSubmittedWorkDone() }
  }, wide ? aim(WIDE[c][w]) : TALL[c][w === 'winter' ? 1 : 0], wide)
  await p.screenshot({ path: `data/menu/${c}-${w}${wide ? '-wide' : ''}.jpg`, type: 'jpeg', quality: 92 }); console.log(c, w, kind); await p.close()
}
await b.close()
