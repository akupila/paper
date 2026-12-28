import * as THREE from 'three/webgpu'
import { MeshBVH } from 'three-mesh-bvh'
import type { Traffic } from './traffic'
import type { Wash } from './wash'
const V3 = THREE.Vector3, { clamp } = THREE.MathUtils

/** Exact ray queries against the city's render geometry. */
export class Collider {
  parts: { bvh: MeshBVH, box: THREE.Box3 }[]; private ray = new THREE.Ray()
  constructor(geos: THREE.BufferGeometry[]) { this.parts = geos.map(g => { const c = new THREE.BufferGeometry(); c.setAttribute('position', new THREE.BufferAttribute(g.attributes.position.array, 3));      // its own hold on the corners: the drawn mesh lets go of them, see src/unload.ts
    c.setIndex(g.index!.clone()); return { bvh: new MeshBVH(c, { targetLeafSize: 12 } as any), box: g.boundingBox!.clone() } }) }
  cast(a: THREE.Vector3, d: THREE.Vector3, len: number): { t: number, n: THREE.Vector3 } | null {
    this.ray.origin.copy(a); this.ray.direction.copy(d); let best: any = null; const p = new V3()
    for (const q of this.parts) { if (!q.box.containsPoint(a)) { const h = this.ray.intersectBox(q.box, p); if (!h || h.distanceTo(a) > len) continue } const h: any = q.bvh.raycastFirst(this.ray, THREE.DoubleSide); if (h && h.distance <= len && (!best || h.distance < best.distance)) best = h }
    if (!best) return null; const n = best.face.normal.clone(); if (n.dot(d) > 0) n.negate(); return { t: best.distance, n }
  }
}

export type Hit = 'none' | 'wall' | 'roof' | 'ground' | 'car'
/**
 * Six-degree-of-freedom glider. Forces come from the relative wind only, so gusts, lee sinks and ridge lift all act by themselves.
 * Wing loading is that of a heavy-card dart: trims near 13 m/s and glides about 7:1 in still air.
 */
/** How much faster it flies than the glider the numbers below were first tuned for. The sink rate stays the same, so it covers more ground in the same time. */
export const PACE = 1.4
export class Flight {
  p = new V3(); v = new V3(); q = new THREE.Quaternion(); w = new V3(); wind = new V3(); air = new V3(); load = 1; bank = 0; elev = 0; impact = 0; lastHit: Hit = 'none'; hitAt = -9; time = 0; rest = 0; damage = 0; alpha = 0; sinBank = 0
  /** Air blown at the plane by fans and rotors, how fast that air turns around the plane's axes, and how badly it is being thrown about (0 to 1). */
  wash?: Wash; blow = new V3(); private spin = new V3(); rough = 0; private five = [new V3(), new V3(), new V3(), new V3(), new V3()]
  tips = [new V3(), new V3(), new V3(), new V3(), new V3()]
  private a = new V3(); private f = new V3(); private m = new V3(); private iq = new THREE.Quaternion(); private r = new V3(); private up = new V3(); private prev = new V3()
  world: Collider
  constructor(world: Collider) { this.world = world }
  launch(p: THREE.Vector3, heading: number, speed: number) { this.p.copy(p); this.q.setFromEuler(new THREE.Euler(-0.05, -heading, 0, 'YXZ')); this.v.set(0, 0.02, -1).applyQuaternion(this.q).multiplyScalar(speed); this.w.set(0, 0, 0); this.time = this.rest = this.damage = this.bank = this.elev = this.rough = 0; this.hitAt = -9 }
  probes() { const o = [[0, 0, 0], [-0.8, 0, 0], [0.8, 0, 0], [0, 0, -0.8], [0, 0, 0.8]]; o.forEach((t, i) => this.tips[i].set(t[0], t[1], t[2]).applyQuaternion(this.q).add(this.p)); return this.tips }
  /** Fans and rotor wakes are only metres across: compare the air at the nose, tail and wingtips. */
  private machines(h: number) {
    const w = this.wash!, F = this.five, O = [[0, 0, 0], [-0.16, 0, 0.1], [0.16, 0, 0.1], [0, 0, -0.2], [0, 0, 0.16]] as const, x = this.r; for (let i = 0; i < 5; i++) { x.set(O[i][0], O[i][1], O[i][2]).applyQuaternion(this.q).add(this.p); w.at(x, this.wind, F[i]); F[i].applyQuaternion(this.iq) }
    this.blow.copy(F[0]).multiplyScalar(2).add(F[1]).add(F[2]).add(F[3]).add(F[4]).multiplyScalar(1 / 6).applyQuaternion(this.q)
    this.spin.set((F[3].y - F[4].y) / 0.36, (F[4].x - F[3].x) / 0.36, (F[2].y - F[1].y) / 0.32); const l = this.spin.length(); if (l > 26) this.spin.multiplyScalar(26 / l)
    this.rough = Math.max(this.rough, Math.min(1, l / 9 + this.blow.length() / 16)); this.rough *= Math.exp(-h * 1.6)
  }
  /** gusts: wind at centre, left, right, nose, tail (xyz_ each) */
  step(dt: number, input: { x: number, y: number }, g: Float32Array, traffic?: Traffic): Hit {
    let hit: Hit = 'none'; const n = Math.max(1, Math.ceil(dt / 0.004)), h = dt / n
    this.bank += (input.x - this.bank) * Math.min(1, dt * 5); this.elev += (input.y - this.elev) * Math.min(1, dt * 5)
    this.wind.lerp(this.r.set(g[0], g[1], g[2]), Math.min(1, dt * 9)); this.wind.y = Math.min(this.wind.y, 0.9 + (this.wind.y - 0.9) * 0.45)
    this.iq.copy(this.q).invert(); this.up.set(0, 1, 0).applyQuaternion(this.q)
    const gu = (i: number) => g[i * 4] * this.up.x + g[i * 4 + 1] * this.up.y + g[i * 4 + 2] * this.up.z, rollG = clamp(gu(1) - gu(2), -3, 3), pitchG = clamp(gu(3) - gu(4), -3, 3)
    const stirred = !!this.wash?.active; if (!stirred) { this.blow.set(0, 0, 0); this.spin.set(0, 0, 0); this.rough *= Math.exp(-dt * 1.6) }
    for (let k = 0; k < n; k++) {
      this.prev.copy(this.p); this.iq.copy(this.q).invert(); if (stirred) this.machines(h); this.air.copy(this.v).sub(this.wind).sub(this.blow); this.a.copy(this.air).applyQuaternion(this.iq); const V = Math.max(this.a.length(), 0.05), a = this.a
      const al = Math.atan2(-a.y, -a.z) + 0.115, be = Math.asin(clamp(a.x / V, -1, 1)), qn = V * V / (81 * PACE * PACE); this.alpha = al
      const st = THREE.MathUtils.smoothstep(Math.abs(al), 0.26, 0.46), cl = (1 - st) * 2.9 * al + st * 1.05 * Math.sin(2 * al), cd = 0.030 + 0.13 * cl * cl * (1 - st) + st * 1.5 * Math.sin(al) ** 2 + 0.7 * be * be + this.damage * 0.03
      const K = 9.81 / (0.44 * 81 * PACE * PACE), L = K * V * V * cl, D = K * V * V * cd / PACE          // cl = .44 carries the weight at 9 m/s times PACE
      this.r.copy(a).multiplyScalar(1 / V); this.f.set(0, -this.r.z, this.r.y).normalize().multiplyScalar(L); this.f.addScaledVector(this.r, -D); this.f.x -= K * V * V * be * 0.55; this.load = L / 9.81
      this.f.applyQuaternion(this.q); this.f.y -= 9.81; this.v.addScaledVector(this.f, h)
      const trim = 0.106 + this.elev * 0.10 + (1 / Math.max(0.72, Math.sqrt(Math.max(0, 1 - this.sinBank * this.sinBank))) - 1) * 0.11, rr = V / (9 * PACE), w = this.w
      // steering asks for a bank angle, and the folded dihedral brings the wings level again
      const right = this.r.set(1, 0, 0).applyQuaternion(this.q), bk = -Math.asin(clamp(right.y, -1, 1)), upright = this.up.y > 0 ? 1 : -1, roll = clamp((this.bank * 0.72 - bk * upright) * 1.15, -1, 1) * (Math.abs(this.bank) > 0.05 ? 1 : 0.30) * (1 - 0.8 * this.rough)      // steering has little to say while the air itself is turning
      this.sinBank = right.y
      this.m.set(qn * (-34 * (al - trim)) * (1 - 0.45 * st) + pitchG * 0.7 * rr - 6.4 * rr * w.x, qn * (-26 * be) - 4.6 * rr * w.y, qn * (-9.5 * roll + be * 3.0 + this.damage * 0.8) - rollG * 2.4 * rr - 6.2 * rr * w.z)
      if (stirred) { const c = 2.1 * Math.max(rr, 0.6); this.m.x += 6.4 * c * this.spin.x; this.m.y += 4.6 * c * this.spin.y; this.m.z += 6.2 * c * this.spin.z }      // turning air takes the wings along
      // a folded dihedral slowly levels the wings
 this.m.addScaledVector(w, -0.35)
      w.addScaledVector(this.m, h); const wl = w.length(); if (wl > 22) w.multiplyScalar(22 / wl)
      if (wl > 1e-6) this.q.multiply(this.iq.setFromAxisAngle(this.r.copy(w).normalize(), w.length() * h)).normalize()
      this.p.addScaledVector(this.v, h)
      if (this.p.y < 0.2) { this.p.y = 0.2; return 'ground' }
    }
    this.time += dt
    // sweep nose, wing tips and centre
    const mv = this.r.copy(this.v).multiplyScalar(dt), len = mv.length(); if (len > 1e-5) {
      const dir = mv.clone().multiplyScalar(1 / len)
      for (const o of [[0, 0, -0.22], [-0.13, 0.015, 0.15], [0.13, 0.015, 0.15]]) {
        const tip = new V3(o[0], o[1], o[2]).applyQuaternion(this.q), from = this.p.clone().addScaledVector(dir, -len - 0.02).add(tip.clone().multiplyScalar(0.6)), c = this.world.cast(from, dir, len + 0.1)
        if (!c) continue
        const vn = this.v.dot(c.n); if (vn >= 0) continue; this.impact = -vn; hit = c.n.y > 0.6 ? 'roof' : 'wall'
        this.v.addScaledVector(c.n, -vn * 1.32); const t = this.v.clone().addScaledVector(c.n, -this.v.dot(c.n)); this.v.addScaledVector(t, hit === 'roof' ? -Math.min(1, dt * 4 + 0.05) : -0.32); this.p.addScaledVector(c.n, 0.05)
        const tw = tip.cross(c.n).multiplyScalar(this.impact * 9).applyQuaternion(this.iq.copy(this.q).invert()); this.w.add(tw); if (hit === 'wall') { this.w.x += (Math.random() - 0.35) * this.impact * 1.1; this.w.y += (Math.random() - 0.5) * this.impact * 1.6; this.w.z += (Math.random() - 0.5) * this.impact * 1.3; this.damage = Math.min(1, this.damage + this.impact * 0.035) } else this.w.multiplyScalar(0.8)
        break
      }
    }
    if (traffic && this.p.y < 6) for (const c of traffic.nearCars) {
      const dx = this.p.x - c.cur[0], dz = this.p.z - c.cur[2], cs = Math.cos(c.cur[3]), sn = Math.sin(c.cur[3]), l = dx * cs - dz * sn, s = dx * sn + dz * cs
      if (Math.abs(l) < c.len / 2 && Math.abs(s) < c.hw && this.p.y < c.hh) { hit = 'car'; this.impact = 4; const top = this.p.y > c.hh * 0.72; this.v.set(cs * c.v * 1.05, top ? 2.6 : 2, -sn * c.v * 1.05); if (!top) { const o = Math.sign(s) || 1; this.v.x += sn * o * 2.5; this.v.z += cs * o * 2.5 } this.p.y = Math.max(this.p.y, top ? c.hh + 0.06 : this.p.y); this.w.set(Math.random() * 6 - 3, Math.random() * 8 - 4, Math.random() * 8 - 4) }
    }
    if (hit !== 'none') { this.lastHit = hit; this.hitAt = this.time }
    this.rest = this.v.length() < 0.7 || (hit === 'roof' && this.v.length() < 2) ? this.rest + dt : Math.max(0, this.rest - dt * 2)
    return hit
  }
}
