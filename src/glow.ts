import * as THREE from 'three/webgpu'
import { T } from './tsl'
import { CITY } from './city'
import { BALCONY, BALCONY_OUT } from './props'
import { WX, LAMP, LANDMARKS } from './weather'
import type { City } from './world'
const { vec3, dot, max, length, exp, Loop, int, abs } = T

const N = 8, M = 4
const lampAt = Array.from({ length: N }, () => new THREE.Vector4()), lampCol = Array.from({ length: N }, () => new THREE.Vector4()), rayAt = Array.from({ length: M }, () => new THREE.Vector4()), rayDir = Array.from({ length: M }, () => new THREE.Vector4()), rayCol = Array.from({ length: M }, () => new THREE.Vector4())
const uAt = T.uniformArray(lampAt, 'vec4'), uCol = T.uniformArray(lampCol, 'vec4'), uRay = T.uniformArray(rayAt, 'vec4'), uDir = T.uniformArray(rayDir, 'vec4'), uRayCol = T.uniformArray(rayCol, 'vec4')
const score = new Float32Array(N), near = new Float32Array(M)

/** Lamps close to the paper plane light it one by one: everything else gets by with the light volume, but the plane is what you look at all the time.
 *  Whoever owns a lamp offers it each frame; the eight that matter most are kept, and the four nearest laser beams. */
export const glow = {
  at: new THREE.Vector3(), used: 0, rays: 0,
  begin(p: THREE.Vector3) { this.at.copy(p); this.used = this.rays = 0; score.fill(0); near.fill(1e9) },
  /** A lamp at x, y, z; colour times strength is what white paper sends back at one metre; `soft` is its size in metres. */
  add(x: number, y: number, z: number, r: number, g: number, b: number, soft = 1.5) {
    const p = this.at, d2 = (x - p.x) ** 2 + (y - p.y) ** 2 + (z - p.z) ** 2 + soft * soft, s = (r + g + b) / d2; if (s < 0.004) return
    let k = 0; if (this.used < N) k = this.used++; else { for (let i = 1; i < N; i++) if (score[i] < score[k]) k = i; if (score[k] >= s) return }
    score[k] = s; lampAt[k].set(x, y, z, soft * soft); lampCol[k].set(r, g, b, 0)
  },
  /** A thin beam from o along d (unit length). It draws a bright line across the paper, and what it lights up in the air tints the plane from close by. */
  ray(ox: number, oy: number, oz: number, dx: number, dy: number, dz: number, len: number, r: number, g: number, b: number) {
    const p = this.at, vx = p.x - ox, vy = p.y - oy, vz = p.z - oz, t = vx * dx + vy * dy + vz * dz; if (t < 0.5 || t > len) return
    const ex = vx - dx * t, ey = vy - dy * t, ez = vz - dz * t, d = Math.hypot(ex, ey, ez); if (d > 14) return
    this.add(p.x - ex, p.y - ey, p.z - ez, r * 0.5, g * 0.5, b * 0.5, 0.8); if (d > 1.2) return
    let k = 0; if (this.rays < M) k = this.rays++; else { for (let i = 1; i < M; i++) if (near[i] > near[k]) k = i; if (near[k] <= d) return }
    near[k] = d; rayAt[k].set(ox, oy, oz, 0); rayDir[k].set(dx, dy, dz, 0); rayCol[k].set(r, g, b, 0)
  },
  commit() { for (let i = this.used; i < N; i++) lampCol[i].set(0, 0, 0, 0); for (let i = this.rays; i < M; i++) rayCol[i].set(0, 0, 0, 0) },
}
/** What those lamps add to a sheet of paper: `paper` is its colour, `through` the share that shines through the folded layers. */
export const glowOn = (P: any, n: any, paper: any, through: any) => {
  const sum = vec3(0).toVar()
  Loop({ start: int(0), end: int(N), type: 'int', condition: '<' }, ({ i }: any) => {
    const a = uAt.element(i), d = a.xyz.sub(P).toVar(), r2 = dot(d, d), nl = dot(n, d).div(max(length(d), 0.01)).toVar(), k = uCol.element(i).xyz.div(r2.add(a.w))
    sum.addAssign(k.mul(paper.mul(max(nl.mul(0.72).add(0.28), 0)).add(through.mul(max(nl.negate(), 0)).mul(1.5))))
  })
  Loop({ start: int(0), end: int(M), type: 'int', condition: '<' }, ({ i }: any) => {
    const D = uDir.element(i).xyz, v = P.sub(uRay.element(i).xyz).toVar(), q = length(v.sub(D.mul(dot(v, D)))).toVar(), nl = abs(dot(n, D)).mul(0.7).add(0.3)
    sum.addAssign(uRayCol.element(i).xyz.mul(exp(q.mul(q).div(-0.0011)).mul(26).add(exp(q.mul(-13)).mul(2.2))).mul(nl).mul(paper))
  })
  return sum.div(max(max(sum.x, sum.y), sum.z).mul(0.22).add(1))      // paper right under a lamp is bright, but does not outshine it
}


/** Lamps that never move: street lamps, those of the landmarks, and the ones beside you on the balcony. */
export function makeFixed(city: City, lights: Record<string, number[]>) {
  const cells = new Map<number, number[]>(), F: number[] = [], S = 32, key = (x: number, z: number) => (Math.floor(x / S) + 400) * 1024 + Math.floor(z / S) + 400
  const put = (x: number, y: number, z: number, power: number, down: number, tone: number) => { const k = key(x, z), i = F.length; F.push(x, y, z, power, down, tone); const c = cells.get(k); if (c) c.push(i); else cells.set(k, [i]) }
  if (WX.lamps) {
    const s = city.props.lamp; for (let i = 0; i < s.length; i += 7) { const arm = s[i + 4] * 2.5; put(s[i] + Math.cos(s[i + 3]) * arm, s[i + 1] + s[i + 5] * 9, s[i + 2] - Math.sin(s[i + 3]) * arm, 15 * WX.lamps, 1, 0) }
    for (const l of LANDMARKS) { const p = lights[l.model] ?? [], c = Math.cos(l.yaw), q = Math.sin(l.yaw); for (let i = 0; i < p.length; i += 3) put(p[i] * c + p[i + 2] * q + l.at[0], p[i + 1] + l.at[1], p[i + 2] * c - p[i] * q + l.at[2], l.model === 'liberty' ? 160 : 4 * WX.lamps, 0, 1) }
    const O = BALCONY_OUT; for (const side of [-1, 1]) put(BALCONY.x + O.x * 2.85 - O.z * 2.6 * side, BALCONY.y + 1.5, BALCONY.z + O.z * 2.85 + O.x * 2.6 * side, 1.1 * WX.lamps * (CITY.balcony === 'balcony' ? 0 : 1), 0, 1)
    put(BALCONY.x + O.x * 0.35, BALCONY.y + 2.0, BALCONY.z + O.z * 0.35, 2.6 * WX.lamps, 0, 1)      // the lamps and the lit door behind you
  }
  const tone = [[1, 0.66, 0.34], [1, 0.60, 0.29]].map(c => c.map((v, i) => v * LAMP[i]))
  return () => {
    const p = glow.at; for (let i = -1; i <= 1; i++) for (let j = -1; j <= 1; j++) {
      const c = cells.get(key(p.x + i * S, p.z + j * S)); if (!c) continue
      for (const k of c) { const w = F[k + 3] * (F[k + 4] ? (p.y < F[k + 1] ? 1 : 0.12) : 1), q = tone[F[k + 5]]; glow.add(F[k], F[k + 1], F[k + 2], q[0] * w, q[1] * w, q[2] * w, F[k + 4] ? 2.5 : 0.7) }
    }
  }
}
