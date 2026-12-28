// Turns a pretend phone and checks where the camera looks: node scripts/tilt.mjs  (dev server must be running)
import puppeteer from 'puppeteer-core'
const b = await puppeteer.launch({ executablePath: '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome', headless: true, protocolTimeout: 300000, args: ['--enable-unsafe-webgpu', '--use-angle=metal'] }), p = await b.newPage(); p.on('pageerror', e => console.log('error', String(e).slice(0, 300)))
await p.setViewport({ width: 402, height: 690, deviceScaleFactor: 2, isMobile: true, hasTouch: true }); await p.goto(`http://localhost:${process.env.PORT ?? 5199}/?city=dubai&weather=rain&phone=1`); await p.waitForFunction(() => window.__dbg?.frames() > 100, { timeout: 200000 }); await new Promise(r => setTimeout(r, 1500))
console.log(await p.evaluate(async () => {
  const d = window.__dbg, out = [], w = ms => new Promise(r => setTimeout(r, ms)), D = Math.PI / 180, deg = x => (x / D).toFixed(0).padStart(5)
  const q = new d.THREE.Quaternion(), X = d.THREE, held = { a: 40, b: 50, g: 0 }; let now = { ...held }; setInterval(() => dispatchEvent(new DeviceOrientationEvent('deviceorientation', { alpha: now.a, beta: now.b, gamma: now.g })), 16)
  // angles of a phone held at 50 degrees, turned about the vertical by `turn` to the right and banked by `bank` in the plane of its screen
  const pose = (turn, tip = 0, bank = 0) => { q.setFromEuler(new X.Euler((held.b + tip) * D, (held.a - turn) * D, 0, 'YXZ')); q.multiply(new X.Quaternion().setFromAxisAngle(new X.Vector3(0, 1, 0), bank * D)); const e = new X.Euler().setFromQuaternion(q, 'YXZ'); now = { a: e.y / D, b: e.x / D, g: -e.z / D } }
  ;[...document.querySelectorAll('button')].find(x => x.textContent === 'Fly').click(); await w(2200)
  for (const [n, ...v] of [['straight', 0], ['30 right', 30], ['30 left', -30], ['60 right', 60], ['20 up', 0, 20], ['20 down', 0, -20], ['banked 25', 0, 0, 25], ['straight', 0]]) { pose(...v); await w(700); d.fl.p.y = Math.max(d.fl.p.y, 200); out.push(`${n.padEnd(10)} looks ${deg(d.glance.yaw)} to the right, ${deg(d.glance.pitch)} up   (${d.state()}, live ${d.tilt.live})`) }
  return out.join('\n')
})); await b.close()
