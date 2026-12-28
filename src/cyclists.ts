import * as THREE from 'three/webgpu'
import { Stream, CLOTHES, type Models } from './props'
import { carMap } from './shadows'
import { detail3d } from './env'
import { chosen, CITY } from './city'
import { weather, DEEP, WX } from './weather'
import { Flares } from './flares'
import type { Roads } from './roads'
import type { Car } from './traffic'

const MANY = { nyc: 300, tokyo: 420, paris: 700, dubai: 0, helsinki: 320 }[chosen ?? 'nyc'], SHARE = { rain: 0.75, dusk: 1, winter: DEEP ? 0.06 : 0.35 }[weather]
/** The bags of those who bring dinner. */
const BAGS = { nyc: [[0.62, 0.05, 0.02], [0.55, 0.10, 0.01]], tokyo: [[0.02, 0.28, 0.07], [0.60, 0.04, 0.03]], paris: [[0.02, 0.28, 0.07], [0.0, 0.45, 0.42]], dubai: [[0.6, 0.2, 0.02]], helsinki: [[0.0, 0.32, 0.62], [0.62, 0.01, 0.16]] }[chosen ?? 'nyc']
const SIDE = CITY.leftHand ? -1 : 1, LANE = 3.1, REACH = 340, NEAR = 45, AWAKE = 420
export type Bike = { seg: number, next: number, s: number, v: number, v0: number, y: number, yaw: number, turns: number, stuck: number, look: number, tall: number, col: number[], cur: Float32Array, prev: Float32Array, t: number, seen: number, on: boolean }

/** Cyclists keep to the kerb of the streets the cars use, wait at the same lights, and pass the queue on the inside. */
export function makeCyclists(scene: THREE.Scene, models: Models, roads: Roads, carsNear: (x: number, z: number, r: number, f: (c: Car) => void) => void, seed = 19) {
  const count = Math.round(MANY * SHARE); if (!count || !models.rider0) return null
  let r = seed; const rnd = () => (r = (r * 16807) % 2147483647) / 2147483647
  const S = roads.segs, kerb: number[] = [], bikes: Bike[] = [], A = [0, 0], B = [0, 0]; for (let i = 0; i < roads.L; i++) if (S[i].k === 0 && S[i].len > 14 && Math.hypot(S[i].x, S[i].z) < 1500) kerb.push(i)
  /** How far to the side of the lane's middle they ride: as near the kerb as the street allows, or clear of the parked cars where there is room for any. */
  const edge = (i: number) => { const L = S[i], room = L.w / 2 - (L.one ? (L.n - 1) / 2 : L.n - 0.5) * LANE; return -Math.max(0.3, Math.min(1.36, room - (room < 2.6 ? 0.4 : 2.25))) }
  const choose = (b: Bike) => { const L = S[b.seg]; b.next = -1; if (L.move || !L.out.length) return; let sum = 0; const w = L.out.map(m => { const M = S[m], q = (M.t === 0 ? 5 : M.t === 1 ? 1.6 : M.t === 2 ? 0.5 : 0.01) * (S[M.to].k === 0 ? 3 : 1); sum += q; return q }); let q = rnd() * sum; for (let i = 0; i < w.length; i++) { q -= w[i]; if (q <= 0) { b.next = L.out[i]; return } } b.next = L.out[0] }
  const pose = (b: Bike, dt: number) => {
    const L = S[b.seg]; roads.spot(L, Math.max(0, b.s - 0.6), B); roads.spot(L, Math.min(L.len, b.s + 0.6), A); const dx = A[0] - B[0], dz = A[1] - B[1], n = Math.hypot(dx, dz) || 1, w = b.y * SIDE; roads.spot(L, b.s, A)
    let e = Math.atan2(-dz, dx) - b.yaw; e -= Math.round(e / 6.2831853) * 6.2831853; b.yaw += dt > 0 ? e * Math.min(1, dt * 7) : e; b.cur[0] = A[0] + dz / n * w; b.cur[1] = 0.01; b.cur[2] = A[1] - dx / n * w; b.cur[3] = b.yaw
  }
  const place = (b: Bike, ex = 1e9, ez = 0) => { for (let k = 0; k < 30; k++) { b.seg = kerb[Math.floor(rnd() * kerb.length)]; b.s = rnd() * S[b.seg].len; roads.spot(S[b.seg], b.s, A); if (Math.hypot(A[0] - ex, A[1] - ez) > REACH + 60) break } b.y = edge(b.seg); choose(b); pose(b, 0); b.prev.set(b.cur); b.seen = -9 }
  for (let i = 0; i < count; i++) {
    const look = rnd() < (WX.night ? 0.22 : 0.12) ? 3 : Math.floor(rnd() * 3), b: Bike = { seg: 0, next: -1, s: 0, v: 4, v0: 4.2 + rnd() * 2.4 + (look === 3 ? 1 : 0), y: 0, yaw: 0, turns: rnd() * 9, stuck: 0, look, tall: 0.95 + rnd() * 0.1, col: [...(look === 3 ? BAGS[Math.floor(rnd() * BAGS.length)] : CLOTHES[Math.floor(rnd() * CLOTHES.length)]), 1], cur: new Float32Array(4), prev: new Float32Array(4), t: 0, seen: -9, on: false }
    place(b); bikes.push(b)
  }
  const near = [0, 1, 2, 3].map(i => new Stream(models[`rider${i}`], 60, 'ride', false, carMap.scene, scene, 1).name('cyclist')), far = [0, 1, 2, 3].map(i => new Stream(models[`rider${i}lo`], 160, 'ride', false, undefined, scene, 1).name('cyclist')), flares = WX.night ? new Flares(120) : null
  // who is where: every cyclist near the eye is entered in the four squares it may matter to
  const grid = new Map<number, Bike[]>(), row = new Map<number, Bike[]>(), cell = (i: number, j: number) => (i + 99) * 256 + j + 99
  const fr = new THREE.Frustum(), pm = new THREE.Matrix4(), sph = new THREE.Sphere(new THREE.Vector3(), 1.4); let frame = 0, shown = 0
  /** What a cyclist leaves of the free road ahead of a car, and how fast it moves away. */
  const ahead = (c: Car, gap: number) => {
    const x = c.cur[0], z = c.cur[2], l = grid.get(cell(Math.floor(x / 32), Math.floor(z / 32))); if (!l) return gap; const cs = Math.cos(c.cur[3]), sn = Math.sin(c.cur[3])
    for (const b of l) { const dx = b.cur[0] - x, dz = b.cur[2] - z, f = dx * cs - dz * sn - c.len / 2; if (f < 0 || f > 15 || Math.abs(dx * sn + dz * cs) > c.hw + 0.34) continue; const g = Math.max(f - 1.3, 0.1); if (g < gap) { gap = g; roads.aheadV = Math.max(0, b.v * Math.cos(b.yaw - c.cur[3])) } }
    return gap
  }
  const ride = (b: Bike, h: number, ex: number, ez: number) => {
    const L = S[b.seg]; let gap = 1e3, limit = L.move ? Math.min(b.v0, Math.max(3, L.v)) : b.v0
    for (const o of row.get(b.seg)!) if (o !== b && o.s > b.s) gap = Math.min(gap, o.s - b.s - 1.95)
    if (!L.move && b.next >= 0) { const M = S[b.next], rest = L.len - b.s - 0.9; if (rest < 30 && rest > -0.6) { const l = roads.light(M.j, M.ph); if (l === 0 || (l === 2 && rest > b.v * b.v / 5)) gap = Math.min(gap, Math.max(rest, 0.05)) } }
    if (b.on && b.stuck < 3) {
      const cs = Math.cos(b.yaw), sn = Math.sin(b.yaw)
      carsNear(b.cur[0] + cs * 6, b.cur[2] - sn * 6, 8, c => { const dx = c.cur[0] - b.cur[0], dz = c.cur[2] - b.cur[2], f = dx * cs - dz * sn, a = c.cur[3] - b.yaw, C = Math.abs(Math.cos(a)), N = Math.abs(Math.sin(a)); if (f < 0 || Math.abs(dx * sn + dz * cs) > C * c.hw + N * c.len / 2 + 0.33) return; const g = f - C * c.len / 2 - N * c.hw - 0.95; if (g > -1.2 && g < gap) gap = Math.max(g, 0.05) })
    }
    const want = 0.8 + Math.max(0, b.v * 0.9 + b.v * b.v / 7); b.v = Math.max(0, b.v + Math.max(-4, 1.1 * (1 - (b.v / limit) ** 4 - (want / Math.max(gap, 0.1)) ** 2)) * h); if (gap < 0.15) b.v = 0
    b.stuck = b.v < 0.2 && gap < 3 ? b.stuck + h : Math.max(0, b.stuck - h * 2); b.s += b.v * h; b.turns -= b.v * h / 5 * 6.2831853; if (!L.move) b.y += Math.max(-1.1 * h, Math.min(1.1 * h, edge(b.seg) - b.y)) * Math.min(1, b.v / 2)
    if (b.s >= L.len) {
      if (!L.move && b.next < 0) { place(b, ex, ez); return } b.s -= L.len
      if (L.move) { b.seg = L.to; const T = S[b.seg]; if (T.k > 0) { const m = T.mates.find(m => S[m].k === 0); if (m !== undefined) { b.seg = m; b.y += T.k * LANE; b.s *= S[m].len / T.len } } choose(b) } else { b.seg = b.next; b.next = -1 }
    }
    pose(b, h)
  }
  return {
    bikes, ahead, get shown() { return shown },
    update(dt: number, cam: THREE.PerspectiveCamera) {
      frame++; shown = 0; for (const l of [near, far]) for (const b of l) b.reset(); flares?.reset(); const e = cam.position, reach = REACH * detail3d.k; grid.clear(); row.clear()
      for (const b of bikes) { const l = row.get(b.seg); if (l) l.push(b); else row.set(b.seg, [b]); b.on = Math.hypot(b.cur[0] - e.x, b.cur[2] - e.z, e.y) < AWAKE }
      for (let i = 0; i < bikes.length; i++) { const b = bikes[i]; b.prev.set(b.cur); b.t += dt; if (!row.has(b.seg)) row.set(b.seg, [b]); if (b.on || (frame + i) % 12 === 0) { if (b.t > 0) ride(b, Math.min(b.t, 0.25), e.x, e.z); b.t = 0 } }
      fr.setFromProjectionMatrix(pm.multiplyMatrices(cam.projectionMatrix, cam.matrixWorldInverse))
      for (const b of bikes) {
        if (!b.on) continue; const x = b.cur[0], z = b.cur[2], i = Math.floor(x / 32 - 0.5), j = Math.floor(z / 32 - 0.5); for (let k = 0; k < 4; k++) { const c = cell(i + (k & 1), j + (k >> 1)), l = grid.get(c); if (l) l.push(b); else grid.set(c, [b]) }
        const d = Math.hypot(x - e.x, z - e.z, e.y); if (d > reach) continue; sph.center.set(x, 1, z); if (d > 25 && !fr.intersectsSphere(sph)) continue
        if (b.seen !== frame - 1) b.prev.set(b.cur); b.seen = frame; shown++; (d < NEAR * detail3d.k ? near : far)[b.look].push(x, 0.01, z, b.cur[3], 1, b.tall, 1, b.turns % 6.2831853, b.col, b.prev)
        if (flares && d < 260) { const c = Math.cos(b.yaw), s = Math.sin(b.yaw); flares.push(x + c * 0.45, 0.95, z - s * 0.45, 0.30, 1.6, 1.6, 1.5); flares.push(x - c * 0.42, 0.72, z + s * 0.42, 0.26, 1.5, 0.05, 0.03) }
      }
      for (const l of [near, far]) for (const b of l) b.commit(); flares?.commit()
    },
  }
}
