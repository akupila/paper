import * as THREE from 'three/webgpu'
import { Stream, type Models } from './props'
import { carMap } from './shadows'
import { detail3d } from './env'
import type { Beams } from './beams'
import type { City } from './world'
import type { Car } from './traffic'

/** What the city build knows of a platform track: its line from the buffer stop to the edge of the map, one point every 4 m, and how far out other tracks join it. */
export type Track = { track: number, clear: number, platform: number, meets: Record<string, number>, pts: [number, number][] }
type Unit = { m: string, len: number, cab?: 1 | -1 }      // cab: the end that has a driver's cab, +1 facing out of the station
type Train = { t: Track, units: Unit[], len: number, s: number, v: number, state: 'in' | 'stand' | 'out' | 'away', wait: number, cars: Car[] }
const LAMPS = [1, 1, 1, 1], DARK = [1, 1, 1, 0]      // cabs coupled in the middle of a train show no lights
const RAIL = 0.36, STEP = 4, OFF = 260      // rail height, spacing of the points, and how far past the map's edge a train is let go

const FLIRT: Unit[] = [{ m: 'flirtA', len: 20.3, cab: -1 }, { m: 'flirtB', len: 17.3 }, { m: 'flirtB', len: 17.3 }, { m: 'flirtA', len: 20.3, cab: 1 }]
const PEND: Unit[] = [{ m: 'pendA', len: 27.2, cab: -1 }, ...Array.from({ length: 4 }, () => ({ m: 'pendB', len: 25.9 })), { m: 'pendA', len: 27.2, cab: 1 }]
const inter = (n: number): Unit[] => [{ m: 'icA', len: 26.4, cab: -1 }, ...Array.from({ length: n }, () => ({ m: 'icB', len: 26.4 })), { m: 'sr3', len: 19, cab: 1 }]

/** Trains at a terminus: they stand at their platforms, leave one after another through the switches, and come back in. Two trains never use lines that meet at the same time. */
export function makeTrains(scene: THREE.Scene, city: City, models: Models, seed = 11) {
  const tracks: Track[] = city.meta.trains ?? []; if (!tracks.length || !models.flirtA_h) return null
  let r = seed; const rnd = () => (r = (r * 16807) % 2147483647) / 2147483647
  const names = Object.keys(models).filter(k => /^(flirt|pend|ic|sr3)[AB]?(_[ht])?$/.test(k)), near: Record<string, Stream> = {}, far: Record<string, Stream> = {}
  for (const k of names) { near[k] = new Stream(models[k], 40, true, false, carMap.scene, scene, 1).name('train'); far[k] = new Stream(models[k + 'lo'], 90, true, false, undefined, scene, 1).name('train') }
  const trains: Train[] = tracks.map(t => {
    // no longer than its platform, nor so long that the tail stands in another train's way
    const room = Math.min(t.platform - 4, ...tracks.filter(o => o !== t && t.track in o.meets).map(o => t.meets[o.track] ?? 1e9)) - t.clear - 6, long = t.track > 4 && t.track < 12, pick = rnd()
    let units: Unit[] = long ? (pick < 0.38 ? PEND : inter(pick < 0.7 ? 6 : 4)) : pick < 0.55 && room > 152 ? [...FLIRT, ...FLIRT] : FLIRT; const size = (u: Unit[]) => u.reduce((a, b) => a + b.len, 0)
    while (size(units) > room && units.length > 4) units = units === PEND ? inter(4) : units[0].m === 'icA' ? inter(units.length - 3) : FLIRT
    const cars = units.map((u): Car => ({ path: -1, lane: 0, s: 0, v: 0, v0: 0, kind: 9, len: u.len, col: [1, 1, 1, 1], cur: new Float32Array(4), prev: new Float32Array(4), hw: 1.6, hh: u.m === 'icB' || u.m === 'icA' ? 5.5 : 4.5, seg: 0 }))
    return { t, units, len: size(units), s: t.clear, v: 0, state: 'stand', wait: 5 + rnd() * 160, cars }
  })
  const end = (q: Train) => (q.t.pts.length - 1) * STEP + OFF
  const clash = (a: Train, b: Train) => b.t.track in a.t.meets || a.t.track in b.t.meets
  const moving = (q: Train) => q.state === 'in' || q.state === 'out', free = (q: Train) => !trains.some(o => o !== q && moving(o) && clash(o, q))
  /** Top speed at a place: a crawl along the platform, slow through the switches, faster beyond. */
  const limit = (s: number) => s < 330 ? 8 + s * 0.012 : s < 800 ? 12 + (s - 330) * 0.017 : 21
  // some are already on their way when the scene opens
  for (const [n, s, state] of [[3, 700, 'in'], [14, 420, 'out'], [8, 1150, 'out'], [18, 1250, 'in'], [6, 900, 'in']] as [number, number, 'in' | 'out'][]) { const q = trains.find(q => q.t.track === n); if (q && free(q)) { q.state = state; q.s = s; q.v = limit(s) } }
  const at = (q: Track, s: number, o: Float32Array | number[]) => { const i = THREE.MathUtils.clamp(Math.floor(s / STEP), 0, q.pts.length - 2), f = s / STEP - i, a = q.pts[i], b = q.pts[i + 1]; o[0] = a[0] + (b[0] - a[0]) * f; o[1] = a[1] + (b[1] - a[1]) * f }
  const A = [0, 0], B = [0, 0], fr = new THREE.Frustum(), pm = new THREE.Matrix4(), sph = new THREE.Sphere(new THREE.Vector3(), 14.5)
  /** A coach rests on its two bogies, so it cuts across the bends like a real one. */
  const pose = (q: Train) => { let s = q.s; for (const c of q.cars) { const m = s + c.len / 2, w = c.len * 0.34; at(q.t, m - w, A); at(q.t, m + w, B); c.cur[0] = (A[0] + B[0]) / 2; c.cur[1] = RAIL; c.cur[2] = (A[1] + B[1]) / 2; c.cur[3] = Math.atan2(-(B[1] - A[1]), B[0] - A[0]); s += c.len } }
  for (const q of trains) { pose(q); for (const c of q.cars) c.prev.set(c.cur) }
  const turned = [0, 0, 0, 0], before = [0, 0, 0, 0]
  return {
    trains,
    update(dt: number, at_: THREE.Vector3, cam: THREE.PerspectiveCamera, close: Car[], beams: Beams) {
      fr.setFromProjectionMatrix(pm.multiplyMatrices(cam.projectionMatrix, cam.matrixWorldInverse)); for (const k of names) { near[k].reset(); far[k].reset() }
      const e = cam.position, reach = 2400
      for (const q of trains) {
        for (const c of q.cars) c.prev.set(c.cur)
        if (q.state === 'stand') { q.wait -= dt; if (q.wait < 0) { if (free(q)) q.state = 'out'; else q.wait = 6 + rnd() * 8 } }
        else if (q.state === 'away') { q.wait -= dt; if (q.wait < 0) { if (free(q)) { q.state = 'in'; q.s = end(q) - 1; q.v = limit(q.s) } else q.wait = 5 + rnd() * 8 } }
        else {
          const out = q.state === 'out', left = q.s - q.t.clear, want = out ? limit(q.s) : Math.min(limit(q.s), Math.sqrt(Math.max(0, 2 * 0.45 * left)) + 0.12)
          q.v += THREE.MathUtils.clamp(want - q.v, -1.1 * dt, 0.62 * dt); q.s += (out ? q.v : -q.v) * dt
          if (!out && q.s <= q.t.clear + 0.05) { q.s = q.t.clear; q.v = 0; q.state = 'stand'; q.wait = 45 + rnd() * 90 }
          if (out && q.s > end(q)) { q.state = 'away'; q.v = 0; q.wait = 8 + rnd() * 40 }
          pose(q); if (Math.abs(q.cars[0].cur[0] - q.cars[0].prev[0]) + Math.abs(q.cars[0].cur[2] - q.cars[0].prev[2]) > 20) for (const c of q.cars) c.prev.set(c.cur)
        }
        if (q.state === 'away') continue
        const last = q.cars.length - 1, inward = q.state === 'in'
        q.cars.forEach((c, i) => {
          const x = c.cur[0], z = c.cur[2], d = Math.hypot(x - e.x, z - e.z, e.y); c.v = inward ? -q.v : q.v
          if (at_.y < 120 && Math.abs(x - at_.x) < 110 && Math.abs(z - at_.z) < 110) close.push(c)
          if (d > reach) return; sph.center.set(x, 2.6, z); if (d > 70 && !fr.intersectsSphere(sph)) return
          // the Helsinki end is turned round; white lamps lead and red ones follow
          const u = q.units[i], lead = i === (inward ? 0 : last), m = u.m + (u.cab ? lead ? '_h' : '_t' : ''), back = u.cab === -1, inner = u.cab && i > 0 && i < last
          let p: ArrayLike<number> = c.cur, o: ArrayLike<number> = c.prev
          if (back) { for (let j = 0; j < 4; j++) { turned[j] = c.cur[j]; before[j] = c.prev[j] } turned[3] += Math.PI; before[3] += Math.PI; p = turned; o = before }
          if (lead && d < 750) beams.push(p, c.len, 1.35, 1.35, 750)
          ;(d < 190 * detail3d.k ? near : far)[m].push(p[0], p[1], p[2], p[3], 1, 1, 1, 0.5, inner ? DARK : LAMPS, o)
        })
      }
      for (const k of names) { near[k].commit(); far[k].commit() }
    },
  }
}
