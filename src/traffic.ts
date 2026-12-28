import * as THREE from 'three/webgpu'
import { Stream, PAINTS, type Models } from './props'
import { carMap } from './shadows'
import { detail3d } from './env'
import { Beams } from './beams'
import { Flares } from './flares'
import { glow } from './glow'
import { DEEP, WX, LAMP } from './weather'
import { CITY } from './city'
import type { City } from './world'
import { makeTrains } from './trains'
import { makeTransit, type Tram } from './transit'
import { makePeople } from './people'
import { makeCyclists } from './cyclists'
import { Roads, type Mover } from './roads'
import { makeSignals, uSignal } from './signals'

export type Car = { path: number, lane: number, s: number, v: number, v0: number, kind: number, len: number, col: number[], cur: Float32Array, prev: Float32Array, hw: number, hh: number, seg: number, call?: number }
const KINDS = [{ m: 'sedan', len: 4.9, hw: 0.93, hh: 1.45 }, { m: 'suv', len: 4.9, hw: 0.98, hh: 1.76 }, { m: 'taxi', len: 4.9, hw: 0.93, hh: 1.6 }, { m: 'suvtaxi', len: 4.9, hw: 0.98, hh: 1.9 }, { m: 'bus', len: 12.4, hw: 1.3, hh: 3.3 }, { m: 'truck', len: 6.9, hw: 1.15, hh: 3.3 }, { m: 'police', len: 4.9, hw: 0.98, hh: 1.95 }, { m: 'ambulance', len: 7.0, hw: 1.18, hh: 2.9 }]
/** Delivery vans come with the city: four companies each, from scripts/vans.py. Their kinds follow the ones above. */
const VANS = [0, 1, 2, 3].map(i => ({ m: `van${i}`, len: 6.8, hw: 1.1, hh: 3.1 }))
const RED = [1, 0.05, 0.03], BLUE = [0.06, 0.16, 1], WHITE = [0.85, 0.9, 1]
const SIDE = CITY.leftHand ? -1 : 1

/** Cars on the streets (src/roads.ts decides how they drive) and on the elevated roads, which have no junctions and are simply followed from end to end. */
export function makeTraffic(scene: THREE.Scene, city: City, models: Models, seed = 5) {
  let r = seed; const rnd = () => (r = (r * 16807) % 2147483647) / 2147483647
  const all = [...KINDS, ...VANS]
  const looks = (wide: boolean, kerb: boolean, bus: boolean) => { const q = rnd(), kind = kerb && q < (bus ? 0.10 : wide ? 0.03 : 0) ? 4 : q < 0.05 ? 5 : q < 0.125 && models.van0 ? 8 + Math.floor(rnd() * 4) : q < 0.20 ? 2 : q < 0.27 ? 3 : q < 0.62 ? 0 : 1, k = all[kind]; return { kind, len: k.len, hw: k.hw, hh: k.hh, col: [...(kind === 2 || kind === 3 ? CITY.taxi : kind === 5 ? [0.6, 0.6, 0.58] : PAINTS[Math.floor(rnd() * PAINTS.length)]), 1] } }
  // the streets
  const roads = new Roads(city.meta.net, SIDE, seed); roads.fill(DEEP ? 1700 : 2400, l => ({ ...looks(l.w > 13, l.k === 0, l.bus), v0: (l.w > 13 ? 12.5 : 11.5) * (DEEP ? 0.8 : 1) * (0.85 + rnd() * 0.3) }))
  const street = roads.cars as unknown as (Car & Mover)[]
  // elevated roads
  const paths = city.traffic.map(p => { const cum = [0]; for (let i = 1; i < p.pts.length; i++) cum.push(cum[i - 1] + Math.hypot(p.pts[i][0] - p.pts[i - 1][0], p.pts[i][1] - p.pts[i - 1][1])); return { ...p, cum, len: cum[cum.length - 1] } })
  const lanes: Car[][] = [], high: Car[] = []
  paths.forEach((p, pi) => {
    for (let l = 0; l < p.lanes; l++) {
      const row: Car[] = []; let s = rnd() * 30
      while (s < p.len - 8) { const k = looks(false, false, false); row.push({ ...k, path: pi, lane: l, s, v: 6, v0: 17 * (DEEP ? 0.8 : 1) * (0.85 + rnd() * 0.3), cur: new Float32Array(4), prev: new Float32Array(4), seg: 0 }); s += k.len + 9 + rnd() * rnd() * 60 }
      if (row.length) { lanes.push(row); high.push(...row) }
    }
  })
  // some police cars and ambulances among the rest, spread over the middle of town; about half of them are on a call, with their lights going
  const help = !!models.police, kinds = all.map(k => models[k.m] ? k : KINDS[0]); if (help) {
    const pool = street.filter(c => c.kind < 2 && Math.hypot(c.cur[0], c.cur[2]) < 1000 && roads.segs[c.seg].len > 30), used: Car[] = []
    for (let i = 0, guard = 0; i < 18 && guard < 4000; guard++) { const c = pool[Math.floor(rnd() * pool.length)]; if (used.some(o => Math.hypot(o.cur[0] - c.cur[0], o.cur[2] - c.cur[2]) < 150) || (i % 2 === 0 && roads.segs[c.seg].n < 2)) continue; used.push(c); c.kind = i % 3 === 2 ? 7 : 6; const k = KINDS[c.kind]; c.len = k.len; c.hw = k.hw; c.hh = k.hh; c.col = [0.66, 0.67, 0.68, 1]; if (i % 2 === 0) { c.call = rnd(); c.v0 = 15 } i++ }
  }
  const flares = help ? new Flares(60) : null, pulse = (u: number) => { u -= Math.floor(u); return u < 0.09 || (u > 0.17 && u < 0.26) || (u > 0.34 && u < 0.42) ? 1 : 0 }
  const near = kinds.map(k => new Stream(models[k.m], 240, true, false, carMap.scene, scene, 1)), mid = kinds.map(k => new Stream(models[k.m + 'lo'] ?? models[k.m], 900, true, false, carMap.scene, scene, 1)), far = kinds.map(k => new Stream(models[models[k.m + 'far'] && k.m !== 'sedan' && k.m !== 'suv' ? k.m + 'far' : k.m.startsWith('suv') ? 'suvfar' : k.m === 'bus' ? 'buslo' : k.m === 'truck' ? k.m : 'sedanfar'], 2600, true, false, undefined, scene, 1)), fr = new THREE.Frustum(), pm = new THREE.Matrix4(), sph = new THREE.Sphere(new THREE.Vector3(), 9)
  for (const l of [near, mid, far]) for (const b of l) b.name('car')
  const pose = (c: Car, t: number) => {
    const p = paths[c.path], cum = p.cum, top = cum.length - 2; let a = Math.min(c.seg, top); while (a < top && cum[a + 1] <= c.s) a++; while (a > 0 && cum[a] > c.s) a--; c.seg = a; const b = a + 1      // a car is nearly always still on the stretch it was on
    const f = (c.s - cum[a]) / (cum[b] - cum[a] || 1), dx = p.pts[b][0] - p.pts[a][0], dz = p.pts[b][1] - p.pts[a][1], L = Math.hypot(dx, dz) || 1, nx = -dz / L, nz = dx / L    // right of travel
    const lw = p.w > 13 ? 3.2 : 3, off = p.one ? (c.lane - (p.lanes - 1) / 2) * lw : (p.lanes - 1 - c.lane + 0.5) * lw * SIDE, yaw = Math.atan2(-dz, dx)
    let dy = yaw - c.cur[3]; dy -= Math.round(dy / 6.2831853) * 6.2831853; const k = t < 0 ? 1 : Math.min(1, t * c.v * 0.35)
    c.cur[0] = p.pts[a][0] + dx * f + nx * off; c.cur[1] = (p.h ? p.h[a] + (p.h[b] - p.h[a]) * f : p.y ?? 0) + 0.01; c.cur[2] = p.pts[a][1] + dz * f + nz * off; c.cur[3] += dy * k
  }
  high.forEach(c => { pose(c, -1); c.prev.set(c.cur) }); makeSignals(scene, city)
  // where each lane runs, so that lanes nobody can see are driven in coarser steps
  const boxes = lanes.map(row => { const b = new THREE.Box2(); for (const [x, z] of paths[row[0].path].pts) b.expandByPoint(new THREE.Vector2(x, z)); return b }), owed = new Float32Array(lanes.length), eye2 = new THREE.Vector2()
  let tick = 0
  let time = 12
  const nearCars: Car[] = [], beams = new Beams(), REACH = 750, trains = makeTrains(scene, city, models), people = makePeople(scene, city, models)
  // which cars are where, renewed a few times a second, for the trams to look out for
  const grid = new Map<number, Car[]>(), cellOf = (x: number, z: number) => (Math.floor(x / 32) + 99) * 256 + Math.floor(z / 32) + 99
  const carsNear = (x: number, z: number, r: number, f: (c: Car) => void) => { for (let i = Math.floor((x - r) / 32); i <= Math.floor((x + r) / 32); i++) for (let j = Math.floor((z - r) / 32); j <= Math.floor((z + r) / 32); j++) { const l = grid.get((i + 99) * 256 + j + 99); if (l) for (const c of l) f(c) } }
  const transit = makeTransit(scene, city, models, carsNear), close: Tram[] = []
  /** What a tram leaves of the free road ahead of a car: for one that runs in front of it, or is about to cross. */
  if (transit) roads.ahead = (c, gap) => {
    if (!close.length) return gap; const x = c.cur[0], z = c.cur[2]
    for (const t of close) {
      if (Math.abs(x - t.body[0]) + Math.abs(z - t.body[1]) > 110) continue
      const cs = Math.cos(c.cur[3]), sn = Math.sin(c.cur[3]), along = cs * t.dir[0] - sn * t.dir[1]; if (along < -0.8) continue
      let inside = false; for (let k = 0; k < t.body.length && !inside; k += 2) { const dx = t.body[k] - x, dz = t.body[k + 1] - z; inside = Math.abs(dx * cs - dz * sn) < c.len / 2 && Math.abs(dx * sn + dz * cs) < c.hw + 1.1 } if (inside) continue      // caught side by side: drive on, not wait for each other
      for (const [P, on] of [[t.body, true], [t.path, Math.abs(along) < 0.75]] as const) if (on) for (let k = 0; k < P.length; k += 2) {
        const dx = P[k] - x, dz = P[k + 1] - z, f = dx * cs - dz * sn - c.len / 2; if (f < 0 || f > 40 || Math.abs(dx * sn + dz * cs) > c.hw + 1.3) continue
        const g = Math.max(f - 1.4, 0.1); if (g < gap) { gap = g; roads.aheadV = Math.max(0, t.v * along) }
      }
    }
    return gap
  }
  const cyclists = makeCyclists(scene, models, roads, carsNear); if (cyclists) { const trams = roads.ahead; roads.ahead = (c, gap) => cyclists.ahead(c as unknown as Car, trams ? trams(c, gap) : gap) }
  return {
    trains, transit, people, cyclists, all: street, nearCars, count: street.length + high.length, roads,
    update(dt0: number, at: THREE.Vector3, cam: THREE.PerspectiveCamera) {
      time += dt0; fr.setFromProjectionMatrix(pm.multiplyMatrices(cam.projectionMatrix, cam.matrixWorldInverse)); near.forEach(b => b.reset()); mid.forEach(b => b.reset()); far.forEach(b => b.reset()); nearCars.length = 0; beams.reset(); flares?.reset()
      tick++; eye2.set(cam.position.x, cam.position.z); const e = cam.position, reach = 1500 * detail3d.k
      const show = (c: Car) => {
        const x = c.cur[0], z = c.cur[2]; if (at.y < 120 && c.cur[1] < 3 && Math.abs(x - at.x) < 110 && Math.abs(z - at.z) < 110) nearCars.push(c)
        const d = Math.hypot(x - e.x, z - e.z, e.y); if (d > 1500) return
        if (c.call !== undefined && flares) {      // red on one side, blue on the other for the police, red and white for an ambulance
          const cs = Math.cos(c.cur[3]), sn = Math.sin(c.cur[3]), med = c.kind === 7, fx = med ? 1.45 : -0.05, h = med ? 2.36 : 1.88, a = pulse(time * 1.35 + c.call), b = pulse(time * 1.35 + c.call + 0.5), B = med ? WHITE : BLUE, k = WX.night ? 1 : 0.7
          for (const [side, on, q] of [[-1, a, RED], [1, b, B]] as const) if (on) { const px = x + cs * fx + sn * side * 0.45, pz = z - sn * fx + cs * side * 0.45; flares.push(px, h, pz, 1.7, q[0] * 6 * k, q[1] * 6 * k, q[2] * 6 * k); if (WX.night || WX.wet) flares.push(px, 0.07, pz, 17, q[0] * 0.55, q[1] * 0.55, q[2] * 0.55, 1); glow.add(px, h, pz, q[0] * 230, q[1] * 230, q[2] * 230, 1.5) }
        }
        if (at.y < 45 && WX.beams > 0.6 && Math.abs(x - at.x) < 60 && Math.abs(z - at.z) < 60) {      // headlights and tail lights on the plane
          const cs = Math.cos(c.cur[3]), sn = Math.sin(c.cur[3]), dx = at.x - x, dz = at.z - z, u = dx * cs - dz * sn, q = u > 0 ? 1 : -1, L = Math.hypot(dx, dz, at.y) || 1, k = q > 0 ? 34 * WX.beams * THREE.MathUtils.smoothstep(u / L, 0.80, 0.985) + 1.2 : 2.2
          glow.add(x + cs * q * c.len / 2, 0.8, z - sn * q * c.len / 2, k * (q > 0 ? LAMP[0] : 1), k * (q > 0 ? 0.86 * LAMP[1] : 0.05), k * (q > 0 ? 0.64 * LAMP[2] : 0.03), 0.8)
        }
        if (d > reach) return; sph.center.set(x, c.cur[1] + 1, z); if (d > 60 && !fr.intersectsSphere(sph)) return      // close cars stay in: they cast shadows into view
        if (d < REACH) beams.push(c.cur, c.len, c.hw, c.kind > 3 ? 0.85 : 0.68, REACH)
        ;(d < 45 ? near : d < 170 ? mid : far)[c.kind].push(x, c.cur[1], z, c.cur[3], 1, 1, 1, 0.5, c.col, c.prev)
      }
      // beyond 420 m a car moves less than a third of a pixel per frame, beyond `reach` it is not drawn at all
      if (tick % 12 === 1) roads.watch(e.x, e.y, e.z, 420, reach)
      close.length = 0; if (transit) for (const t of transit.trams) if (t.off <= 0 && t.l.kind === 'tram') close.push(t)
      if (dt0 > 0) roads.step(dt0); else for (const c of street) c.prev.set(c.cur); uSignal.value = roads.time
      for (const c of street) if (!c.out) show(c)
      for (let l = 0; l < lanes.length; l++) {
        const row = lanes[l], p = paths[row[0].path], away = Math.hypot(boxes[l].distanceToPoint(eye2), e.y), every = away > reach ? 8 : away > 420 ? 2 : 1; owed[l] += dt0
        const rest = (tick + l) % every !== 0, dt = rest ? 0 : owed[l]; if (rest) { if (away > reach) continue } else owed[l] = 0
        if (!rest) {
          for (let i = 0; i < row.length; i++) {
            const c = row[i], lead = row[(i + 1) % row.length]; let gap = lead === c ? 1e3 : lead.s - c.s; if (gap < 0) gap += p.len + 20; gap -= (lead.len + c.len) / 2; const dv = c.v - lead.v
            const want = 2.2 + Math.max(0, c.v * 1.25 + c.v * dv / 5.3), acc = 2 * (1 - (c.v / c.v0) ** 4 - (want / Math.max(gap, 0.3)) ** 2); c.v = Math.max(0, c.v + Math.max(-7, acc) * dt)
          }
          let wrapped = false
          for (const c of row) { c.prev.set(c.cur); c.s += c.v * dt; if (c.s > p.len) { c.s -= p.len; c.cur[3] = 0; pose(c, -1); c.prev.set(c.cur); wrapped = true } else pose(c, dt) }
          if (wrapped) row.sort((a, b) => a.s - b.s)
        } else for (const c of row) c.prev.set(c.cur)
        if (away <= reach) for (const c of row) show(c)
      }
      if ((transit || cyclists) && tick % 5 === 1) { grid.clear(); for (const c of street) { if (c.out) continue; const k = cellOf(c.cur[0], c.cur[2]), l = grid.get(k); if (l) l.push(c); else grid.set(k, [c]) } }
      trains?.update(dt0, at, cam, nearCars, beams); transit?.update(dt0, at, cam, nearCars, beams); people.update(dt0, cam); cyclists?.update(dt0, cam)
      near.forEach(b => b.commit()); mid.forEach(b => b.commit()); far.forEach(b => b.commit()); beams.commit(); flares?.commit()
    },
  }
}
export type Traffic = ReturnType<typeof makeTraffic>
