import * as THREE from 'three/webgpu'
import { Stream, type Models } from './props'
import { carMap } from './shadows'
import { detail3d } from './env'
import type { Beams } from './beams'
import type { City } from './world'
import type { Car } from './traffic'

type Line = { kind: 'tram' | 'metro', y?: number, pts: [number, number][], stops: number[], cum: number[], len: number }
type Unit = { m: string, len: number, cab?: 1 | -1 }      // cab: +1 at the front, -1 at the back
/** `s` is where the front is; `body` lists points along the vehicle, `path` points it is about to pass, for the cars to give way to. */
export type Tram = { l: Line, units: Unit[], len: number, s: number, v: number, wait: number, next: number, gap: number, held: number, push: number, cars: Car[], body: number[], path: number[], dir: [number, number], off: number }
const LAMPS = [1, 1, 1, 1], ends = (m: string, a: number, b: number, n: number): Unit[] => [{ m: m + 'A', len: a, cab: 1 }, ...Array.from({ length: n }, () => ({ m: m + 'B', len: b })), { m: m + 'A', len: a, cab: -1 }]
const ARTIC = ends('artic', 9.4, 8.8, 1), X54 = ends('x54', 8.1, 6.1, 3), METRO = ends('metro', 17.4, 17.4, 3)

/** Trams in the streets and the metro on its viaduct. They follow the mapped tracks, halt at the mapped stops, and keep their distance from each other and from cars. */
export function makeTransit(scene: THREE.Scene, city: City, models: Models, carsNear: (x: number, z: number, r: number, f: (c: Car) => void) => void, seed = 23) {
  if (!city.meta.transit?.length) return null
  let r = seed; const rnd = () => (r = (r * 16807) % 2147483647) / 2147483647
  const lines: Line[] = city.meta.transit.map((l: Line) => { const cum = [0]; for (let i = 1; i < l.pts.length; i++) cum.push(cum[i - 1] + Math.hypot(l.pts[i][0] - l.pts[i - 1][0], l.pts[i][1] - l.pts[i - 1][1])); return { ...l, cum, len: cum[cum.length - 1] } })
  const names = Object.keys(models).filter(k => /^(artic|x54|metro)[AB](_[ht])?$/.test(k)), near: Record<string, Stream> = {}, far: Record<string, Stream> = {}
  for (const k of names) { near[k] = new Stream(models[k], 40, true, false, carMap.scene, scene, 1).name('train'); far[k] = new Stream(models[k + 'lo'], 160, true, false, undefined, scene, 1).name('train') }
  const spot = (l: Line, s: number, c: { seg: number }, o: number[]) => { const n = l.cum.length - 2; let i = Math.min(c.seg, n); while (i < n && l.cum[i + 1] <= s) i++; while (i > 0 && l.cum[i] > s) i--; c.seg = i; const f = (s - l.cum[i]) / (l.cum[i + 1] - l.cum[i] || 1), a = l.pts[i], b = l.pts[i + 1]; o[0] = a[0] + (b[0] - a[0]) * f; o[1] = a[1] + (b[1] - a[1]) * f }
  const A = [0, 0], B = [0, 0], hint = { seg: 0 }
  const pose = (t: Tram) => {
    let s = t.s; t.body.length = 0
    for (const c of t.cars) { const m = s - c.len / 2, w = c.len * 0.3; spot(t.l, m - w, c, A); spot(t.l, m + w, c, B); c.cur[0] = (A[0] + B[0]) / 2; c.cur[1] = t.l.y ?? 0.02; c.cur[2] = (A[1] + B[1]) / 2; c.cur[3] = Math.atan2(-(B[1] - A[1]), B[0] - A[0]); const k = c.len / w / 4; for (const e of [2 * k, 2 * k / 3, -2 * k / 3, -2 * k]) t.body.push(c.cur[0] + (B[0] - A[0]) / 2 * e, c.cur[2] + (B[1] - A[1]) / 2 * e); s -= c.len }
    const h = t.cars[0].cur[3]; t.dir[0] = Math.cos(h); t.dir[1] = -Math.sin(h)
  }
  const trams: Tram[] = []
  for (const l of lines) {
    const metro = l.kind === 'metro', n = Math.max(1, Math.round(l.len / (metro ? 1900 : 1500)))
    for (let i = 0; i < n; i++) {
      const units = metro ? METRO : rnd() < 0.62 ? ARTIC : X54, len = units.reduce((a, u) => a + u.len, 0), s = Math.min(l.len - 30, len + (i + 0.15 + rnd() * 0.6) * l.len / n)
      const cars = units.map((u): Car => ({ path: -1, lane: 0, s: 0, v: 0, v0: 0, kind: 9, len: u.len, col: LAMPS, cur: new Float32Array(4), prev: new Float32Array(4), hw: metro ? 1.36 : 1.2, hh: metro ? 3.8 : 3.6, seg: 0 }))
      const t: Tram = { l, units, len, s, v: 6, wait: 0, next: Math.max(0, l.stops.findIndex(q => q > s + 25)), gap: 1e3, held: 0, push: 0, cars, body: [], path: [], dir: [1, 0], off: 0 }; if (!l.stops.some(q => q > s + 25)) t.next = l.stops.length
      pose(t); if (trams.some(o => o.l.kind === l.kind && o.body.some((x, k) => k % 2 === 0 && Math.hypot(x - t.body[0], o.body[k + 1] - t.body[1]) < 55))) continue
      for (const c of cars) c.prev.set(c.cur); trams.push(t)
    }
  }
  /** Free track ahead of the front, up to its braking distance. */
  const look = (t: Tram) => {
    const reach = Math.min(70, t.v * t.v / 2 + 12), P: number[] = []; for (let d = 1; d <= reach; d += 2) { spot(t.l, t.s + d, hint, A); P.push(A[0], A[1]) }
    t.path.length = 0; for (let i = 0; i < P.length && i < 2 + t.v * 2.4; i += 4) t.path.push(P[i], P[i + 1])
    let gap = 1e3; if (t.push > 0 || t.l.kind === 'metro') { t.gap = gap; return }
    const test = (x: number, z: number, w: number) => { for (let i = 0; i < P.length; i += 2) { const dx = P[i] - x, dz = P[i + 1] - z; if (dx * dx + dz * dz < w * w) { gap = Math.min(gap, i - 1.2); return } } }
    for (const o of trams) if (o !== t && o.off <= 0 && o.l.kind === 'tram' && Math.hypot(o.body[0] - P[0], o.body[1] - P[1]) < reach + 50) for (let k = 0; k < o.body.length; k += 2) test(o.body[k], o.body[k + 1], 2.25)
    carsNear(P[0], P[1], reach, c => { const cs = Math.cos(c.cur[3]), sn = -Math.sin(c.cur[3]); if (cs * t.dir[0] + sn * t.dir[1] < -0.8) return; for (const e of c.len > 8 ? [-0.5, -0.17, 0.17, 0.5] : [-0.45, 0, 0.45]) test(c.cur[0] + cs * c.len * e, c.cur[2] + sn * c.len * e, 1.3 + c.hw) })
    t.gap = gap
  }
  const fr = new THREE.Frustum(), pm = new THREE.Matrix4(), sph = new THREE.Sphere(new THREE.Vector3(), 10), turned = [0, 0, 0, 0], before = [0, 0, 0, 0]; let tick = 0
  return {
    trams,
    update(dt: number, at: THREE.Vector3, cam: THREE.PerspectiveCamera, close: Car[], beams: Beams) {
      tick++; fr.setFromProjectionMatrix(pm.multiplyMatrices(cam.projectionMatrix, cam.matrixWorldInverse)); for (const k of names) { near[k].reset(); far[k].reset() }
      const e = cam.position
      trams.forEach((t, q) => {
        const metro = t.l.kind === 'metro', l = t.l
        if (t.off > 0) {      // out of the map for a while, then back at the start of its line once there is room
          t.off -= dt; if (t.off > 0) return
          spot(l, 0, hint, A); if (trams.some(o => o !== t && o.off <= 0 && o.l.kind === l.kind && o.body.some((x, k) => k % 2 === 0 && Math.hypot(x - A[0], o.body[k + 1] - A[1]) < 60))) { t.off = 4; return }
          t.s = 0; t.next = 0; t.v = metro ? 16 : 8; t.held = 0; pose(t); for (const c of t.cars) c.prev.set(c.cur)
        }
        for (const c of t.cars) c.prev.set(c.cur)
        if (dt > 0) {
          if ((tick + q) % 4 === 0) look(t); else t.gap -= t.v * dt
          t.push -= dt
          // slower through curves
          spot(l, t.s, t.cars[0], A); const x0 = A[0], z0 = A[1]; spot(l, t.s + 7, hint, A); spot(l, t.s + 14, hint, B); let bend = Math.atan2(B[1] - A[1], B[0] - A[0]) - Math.atan2(A[1] - z0, A[0] - x0); bend = Math.abs(bend - Math.round(bend / 6.2831853) * 6.2831853)
          let want = Math.min(metro ? 20 : 11.5, Math.sqrt((metro ? 3 : 0.9) * 7 / Math.max(bend, 0.01)) + 0.8)
          const stop = l.stops[t.next], left = stop === undefined ? 1e4 : stop - t.s, brake = metro ? 0.9 : 1.1
          if (t.wait > 0) { t.wait -= dt; want = 0; if (t.wait <= 0) t.next++ } else if (left < 0.4) { t.wait = (metro ? 20 : 11) + rnd() * 9; want = 0 }
          else want = Math.min(want, Math.sqrt(2 * brake * Math.max(left, 0)) + 0.15)
          if (t.gap < 900) want = Math.min(want, Math.sqrt(2 * 1.5 * Math.max(0, t.gap - 1.6)))
          if (t.v < 0.2 && t.wait <= 0) { t.held += dt; if (t.held > 80) { t.push = 5; t.held = 0; t.gap = 1e3 } } else t.held = 0      // two that wait for each other: one of them goes
          t.v = Math.max(0, t.v + THREE.MathUtils.clamp(want - t.v, -2.6 * dt, (metro ? 0.9 : 1.1) * dt)); t.s += t.v * dt; pose(t)
          if (t.s - t.len > l.len + 5) { t.off = 5 + rnd() * 30; return }
        }
        t.cars.forEach((c, i) => {
          const x = c.cur[0], z = c.cur[2], d = Math.hypot(x - e.x, z - e.z, e.y - c.cur[1]); c.v = t.v
          if (!metro && at.y < 120 && Math.abs(x - at.x) < 110 && Math.abs(z - at.z) < 110) close.push(c)
          if (d > 2200 * detail3d.k) return; sph.center.set(x, c.cur[1] + 2, z); if (d > 60 && !fr.intersectsSphere(sph)) return
          const u = t.units[i], m = u.m + (u.cab === 1 ? '_h' : u.cab ? '_t' : ''); let p: ArrayLike<number> = c.cur, o: ArrayLike<number> = c.prev
          if (u.cab === -1) { for (let j = 0; j < 4; j++) { turned[j] = c.cur[j]; before[j] = c.prev[j] } turned[3] += Math.PI; before[3] += Math.PI; p = turned; o = before }
          if (u.cab === 1 && d < 750) beams.push(p, c.len, 1.1, 0.9, 750)
          ;(d < 170 * detail3d.k ? near : far)[m].push(p[0], p[1], p[2], p[3], 1, 1, 1, 0.5, LAMPS, o)
        })
      })
      for (const k of names) { near[k].commit(); far[k].commit() }
    },
  }
}
