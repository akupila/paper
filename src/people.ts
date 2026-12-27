import * as THREE from 'three/webgpu'
import { Stream, CLOTHES, type Models } from './props'
import { carMap } from './shadows'
import { detail3d } from './env'
import { chosen } from './city'
import { weather, DEEP } from './weather'
import type { City } from './world'

/** People per metre of pavement on an autumn afternoon. */
const CROWD = { nyc: 0.10, tokyo: 0.09, paris: 0.07, dubai: 0.014, helsinki: 0.045 }[chosen ?? 'nyc'], BUSY = { rain: 0.8, dusk: 1, winter: chosen === 'dubai' ? 1.3 : DEEP ? 0.7 : 0.5 }[weather]
const STRIDE = 1.45, REACH = 340, NEAR = 42

/** People on the pavements. Where somebody is follows from the time alone, so those out of sight cost nothing. */
export function makePeople(scene: THREE.Scene, city: City, models: Models, seed = 77) {
  let r = seed; const rnd = () => (r = (r * 16807) % 2147483647) / 2147483647
  type Walk = { p: Float32Array, cum: Float32Array, len: number, loop: boolean, box: THREE.Box2, from: number, to: number }
  const walks: Walk[] = [], S: number[] = [], V: number[] = [], side: number[] = []
  for (const w of (city.meta.walks ?? []) as number[][]) {
    const n = (w.length - 1) / 2, p = new Float32Array(n * 2), cum = new Float32Array(n), box = new THREE.Box2(), v = new THREE.Vector2()
    for (let i = 0; i < n; i++) { p[i * 2] = w[1 + i * 2] / 10; p[i * 2 + 1] = w[2 + i * 2] / 10; box.expandByPoint(v.set(p[i * 2], p[i * 2 + 1])); if (i) cum[i] = cum[i - 1] + Math.hypot(p[i * 2] - p[i * 2 - 2], p[i * 2 + 1] - p[i * 2 - 1]) }
    const len = cum[n - 1], from = S.length, want = len * CROWD * BUSY, count = Math.floor(want) + (rnd() < want % 1 ? 1 : 0)
    for (let i = 0; i < count; i++) {
      const s = rnd() * len * 2, u = (1.05 + rnd() * 0.5) * (DEEP ? 0.82 : 1) * (rnd() < 0.5 ? -1 : 1), o = (rnd() - 0.5) * 1.3; S.push(s); V.push(u); side.push(o)
      if (rnd() < 0.3) { S.push(s + 0.15); V.push(u); side.push(o > 0 ? o - 0.68 : o + 0.68) }      // couples
    }
    if (S.length > from) walks.push({ p, cum, len, loop: w[0] === 1, box, from, to: S.length })
  }
  const n = S.length, last = new Float32Array(n * 4), seen = new Int32Array(n).fill(-9), kind = Uint8Array.from({ length: n }, () => rnd() * 4), tall = Float32Array.from({ length: n }, () => 0.93 + rnd() * 0.13), col = Array.from({ length: n }, () => [...CLOTHES[Math.floor(rnd() * CLOTHES.length)], 1])
  const near = [0, 1, 2, 3].map(i => new Stream(models[`walk${i}${DEEP ? 'w' : ''}`], 120, 'walk', false, carMap.scene, scene, 1).name('people')), far = [0, 1, 2, 3].map(i => new Stream(models[`walk${i}${DEEP ? 'w' : ''}lo`], 700, 'walk', false, undefined, scene, 1).name('people'))
  const fr = new THREE.Frustum(), pm = new THREE.Matrix4(), sph = new THREE.Sphere(new THREE.Vector3(), 1.3), eye = new THREE.Vector2(), A = [0, 0], B = [0, 0], cur = [0, 0.16, 0, 0]
  const spot = (w: Walk, s: number, o: number[]) => {
    s = w.loop ? ((s % w.len) + w.len) % w.len : Math.min(w.len, Math.max(0, s)); let a = 0, b = w.cum.length - 1; while (b - a > 1) { const m = (a + b) >> 1; if (w.cum[m] <= s) a = m; else b = m }
    const f = (s - w.cum[a]) / (w.cum[b] - w.cum[a] || 1), p = w.p; o[0] = p[a * 2] + (p[b * 2] - p[a * 2]) * f; o[1] = p[a * 2 + 1] + (p[b * 2 + 1] - p[a * 2 + 1]) * f
  }
  let t = 100, frame = 0, shown = 0
  return {
    count: n, get shown() { return shown },
    update(dt: number, cam: THREE.PerspectiveCamera) {
      t += dt; frame++; shown = 0; for (const l of [near, far]) for (const b of l) b.reset()
      const e = cam.position, reach = REACH * detail3d.k
      if (e.y < reach) {
        fr.setFromProjectionMatrix(pm.multiplyMatrices(cam.projectionMatrix, cam.matrixWorldInverse)); eye.set(e.x, e.z); const flat = Math.sqrt(reach * reach - e.y * e.y)
        for (const w of walks) {
          if (w.box.distanceToPoint(eye) > flat) continue
          for (let i = w.from; i < w.to; i++) {
            let s = S[i] + V[i] * t, d = V[i] > 0 ? 1 : -1; if (!w.loop) { const q = ((s % (2 * w.len)) + 2 * w.len) % (2 * w.len); if (q > w.len) { s = 2 * w.len - q; d = -d } else s = q }
            spot(w, s - 0.7, A); spot(w, s + 0.7, B); const dx = B[0] - A[0], dz = B[1] - A[1], L = Math.hypot(dx, dz) || 1, x = (A[0] + B[0]) / 2 - dz / L * side[i], z = (A[1] + B[1]) / 2 + dx / L * side[i], far2 = Math.hypot(x - e.x, z - e.z, e.y)
            if (far2 > reach) continue; sph.center.set(x, 1, z); if (far2 > 25 && !fr.intersectsSphere(sph)) continue
            cur[0] = x; cur[2] = z; cur[3] = Math.atan2(-dz * d, dx * d); const o = i * 4, fresh = seen[i] !== frame - 1; if (fresh) last.set(cur, o); seen[i] = frame; shown++
            const h = tall[i]; (far2 < NEAR * detail3d.k ? near : far)[kind[i]].push(x, 0.16, z, cur[3], h, h, h, (s * d / STRIDE % 1) * 6.2831853, col[i], last.subarray(o, o + 4)); last.set(cur, o)
          }
        }
      }
      for (const l of [near, far]) for (const b of l) b.commit()
    },
  }
}
