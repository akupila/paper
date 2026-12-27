import * as THREE from 'three/webgpu'
import type { City } from './world'

/** Air set in motion by machines: exhaust jets above rooftop fans, and the wake of the helicopter. It is far finer than the wind solver's grid, so it is worked out
 *  directly at the plane's nose, tail and wingtips; that these feel different air is what makes the plane tumble. */
export type Fan = { x: number, y: number, z: number, /** radius of the fan and speed of the air leaving it */ r: number, u: number, seed: number }
/** What the helicopter's rotor does at one moment: where the hub is, which way is up and to the right for it, and how fast it moves. */
type Puff = { x: number, y: number, z: number, ux: number, uy: number, uz: number, rx: number, ry: number, rz: number, /** airspeed */ v: number, /** downwash of the whole wake */ w: number, /** strength of the two tip vortices */ g: number, t: number }

const V3 = THREE.Vector3, CELL = 16, key = (x: number, z: number) => (Math.floor(x / CELL) + 512) * 1024 + Math.floor(z / CELL) + 512, { smoothstep, clamp } = THREE.MathUtils
/** Rotor radius, and the speed it gives the air when it hovers: sqrt(weight / (2 rho area)) for 3.7 t. */
export const ROTOR = 5.5; const HOVER = 12.5, WEIGHT = 36300, RHO = 1.225, KEEP = 14, EVERY = 0.12

const hash = (x: number, y: number, z: number) => { let h = Math.imul(x, 374761393) ^ Math.imul(y, 668265263) ^ Math.imul(z, 2147483647 ^ 1274126177); h = Math.imul(h ^ (h >>> 13), 1274126177); return ((h ^ (h >>> 16)) >>> 0) / 2147483648 - 1 }
/** Smooth noise, -1 to 1. */
function noise(x: number, y: number, z: number) {
  const i = Math.floor(x), j = Math.floor(y), k = Math.floor(z), s = (v: number) => v * v * (3 - 2 * v), a = s(x - i), b = s(y - j), c = s(z - k), l = (p: number, q: number, t: number) => p + (q - p) * t
  return l(l(l(hash(i, j, k), hash(i + 1, j, k), a), l(hash(i, j + 1, k), hash(i + 1, j + 1, k), a), b), l(l(hash(i, j, k + 1), hash(i + 1, j, k + 1), a), l(hash(i, j + 1, k + 1), hash(i + 1, j + 1, k + 1), a), b), c)
}

export class Wash {
  fans: Fan[] = []; private grid = new Map<number, Fan[]>(); private trail: Puff[] = []; private last = -9; private hub = new V3(); private seen = false; near: Fan[] = []; t = 0; private from = 0; private to = -1
  constructor(city: City) { for (const f of fansOf(city)) this.add(f) }
  add(f: Fan) { this.fans.push(f); for (let i = -1; i < 2; i++) for (let j = -1; j < 2; j++) { const k = key(f.x + i * CELL, f.z + j * CELL), c = this.grid.get(k); c ? c.push(f) : this.grid.set(k, [f]) } }
  /** Once per frame, with the rotor's hub, its axis and its velocity. */
  rotor(t: number, p: THREE.Vector3, up: THREE.Vector3, right: THREE.Vector3, speed: number) {
    this.hub.copy(p); this.seen = true; if (t - this.last < EVERY && t >= this.last) return; if (t < this.last || t - this.last > 1) this.trail.length = 0; this.last = t
    // the faster it flies, the more air it meets and the less it has to push each part of it (Glauert)
    let vi = HOVER; for (let i = 0; i < 12; i++) vi = (vi + HOVER * HOVER / Math.hypot(speed, vi)) / 2
    this.trail.push({ x: p.x, y: p.y, z: p.z, ux: up.x, uy: up.y, uz: up.z, rx: right.x, ry: right.y, rz: right.z, v: speed, w: vi, g: WEIGHT / (RHO * Math.max(speed, 14) * ROTOR * Math.PI / 2), t }); while (this.trail.length && t - this.trail[0].t > KEEP) this.trail.shift()
  }
  /** Which fans and which part of the wake can matter in this frame. Cheap: in most frames there are none. */
  begin(p: THREE.Vector3, t: number) {
    this.t = t; this.near.length = 0; for (const f of this.grid.get(key(p.x, p.z)) ?? []) if (p.y > f.y - 1 && p.y < f.y + f.r * 44) this.near.push(f)
    this.from = 0; this.to = -1; if (!this.seen) return; let best = 60 * 60, at = -1
    for (let i = 0; i < this.trail.length; i++) { const q = this.trail[i], d = this.sunk(q), a = p.x - q.x + q.ux * d, b = p.y - q.y + q.uy * d, c = p.z - q.z + q.uz * d, r = a * a + b * b + c * c; if (r < best) { best = r; at = i } }
    if (at >= 0) { this.from = Math.max(0, at - 5); this.to = Math.min(this.trail.length - 2, at + 5) }
  }
  /** Touching the rotor or the cabin of the helicopter: the way it is thrown, or null. */
  strike(p: THREE.Vector3, out: THREE.Vector3) {
    const q = this.trail[this.trail.length - 1]; if (!q) return null; const x = p.x - this.hub.x, y = p.y - this.hub.y, z = p.z - this.hub.z, up = x * q.ux + y * q.uy + z * q.uz, r = Math.sqrt(Math.max(0, x * x + y * y + z * z - up * up))
    if (r < ROTOR && Math.abs(up) < 0.3 && r > 0.4) return out.set(-(q.uy * z - q.uz * y), -(q.uz * x - q.ux * z), -(q.ux * y - q.uy * x)).multiplyScalar(14 / r).add({ x: 0, y: -4, z: 0 })      // batted along by a blade
    return r < 1.6 && up < 0 && up > -3.2 ? out.set(x, 0, z).normalize().multiplyScalar(7).setY(-2) : null
  }
  get active() { return this.near.length > 0 || this.to >= this.from }
  /** How far a piece of the wake has gone down since the rotor passed: a hovering rotor blows a column, a fast one leaves a sheet that hardly sinks. */
  private sunk(q: Puff) { const a = this.t - q.t, fast = smoothstep(q.v, 12, 30), s = 1.7 * q.w * (1 - fast) + 1.6 * fast; return s * (1 - Math.exp(-a * 0.22)) / 0.22 }
  /** Velocity of the air at a point. `wind` bends the jets. */
  at(p: THREE.Vector3, wind: THREE.Vector3, out: THREE.Vector3) {
    out.set(0, 0, 0)
    for (const f of this.near) {
      const h = p.y - f.y; if (h < -0.3) continue; const D = f.r * 2, wx = wind.x, wz = wind.z, W = Math.hypot(wx, wz) + 1e-3, J = clamp(f.u / W, 0.8, 12)
      const lean = Math.min(14, J * D * (Math.max(h, 0) / (1.6 * J * D)) ** 3), x = p.x - f.x - wx / W * lean, z = p.z - f.z - wz / W * lean, r = Math.hypot(x, z), b = f.r * 0.9 + Math.max(h, 0) * 0.10 + lean * 0.12; if (r > b * 3) continue      // a jet in a cross wind follows a cube root
      const c = f.u * Math.min(1, 6 * D / Math.max(h, 0.01)) / (1 + lean / (2.5 * J * D)), e = Math.exp(-0.69 * (r / b) ** 2), s = c * e, k = 1.7 / b, up = this.t * c * 0.55, shear = c * (0.16 * e + 0.42 * Math.exp(-(((r / b - 1) * 1.6) ** 2))), S = f.seed * 97      // steady core, ragged edge
      const n = (i: number) => noise(p.x * k + S + i * 31, (p.y - up) * k, p.z * k + i * 17) + 0.6 * noise(p.x * k * 2.3 + i * 13, (p.y - up) * k * 2.3, p.z * k * 2.3 + S)
      out.y += s + shear * n(0); out.x += wx / W * s * Math.min(0.8, lean / Math.max(h, 1)) + z / Math.max(r, 0.2) * s * 0.22 * Math.min(1, r / f.r) + shear * n(1); out.z += wz / W * s * Math.min(0.8, lean / Math.max(h, 1)) - x / Math.max(r, 0.2) * s * 0.22 * Math.min(1, r / f.r) + shear * n(2)      // the blades leave it turning
    }
    if (this.to >= this.from) this.wake(p, out)
    return out
  }
  private wake(p: THREE.Vector3, out: THREE.Vector3) {
    // the nearest point of the trail, between two puffs
    let best = 1e9, q = this.trail[this.from], X = 0, Y = 0, Z = 0, k = 0, tx = 0, ty = 0, tz = 0
    for (let i = this.from; i <= this.to; i++) {
      const a = this.trail[i], b = this.trail[i + 1], da = this.sunk(a), db = this.sunk(b), ax = a.x - a.ux * da, ay = a.y - a.uy * da, az = a.z - a.uz * da, ex = b.x - b.ux * db - ax, ey = b.y - b.uy * db - ay, ez = b.z - b.uz * db - az, l = ex * ex + ey * ey + ez * ez + 1e-6
      const s = clamp(((p.x - ax) * ex + (p.y - ay) * ey + (p.z - az) * ez) / l, 0, 1), dx = p.x - ax - ex * s, dy = p.y - ay - ey * s, dz = p.z - az - ez * s, d = dx * dx + dy * dy + dz * dz
      if (d < best) { best = d; q = a; X = dx; Y = dy; Z = dz; k = s; const m = 1 / Math.sqrt(l); tx = ex * m; ty = ey * m; tz = ez * m }
    }
    const age = this.t - q.t - k * EVERY, fast = smoothstep(q.v, 12, 30), old = Math.exp(-age / 7), hx = p.x - this.hub.x, hy = p.y - this.hub.y, hz = p.z - this.hub.z, below = -(hx * q.ux + hy * q.uy + hz * q.uz)
    let rough = 0
    if (fast < 1) {      // a column of air blown down: it speeds up to twice the speed at the rotor while it narrows, then breaks up
      const along = X * q.ux + Y * q.uy + Z * q.uz, r = Math.hypot(X - q.ux * along, Y - q.uy * along, Z - q.uz * along), zed = this.sunk(q), R = ROTOR * (0.78 + zed * 0.012), s = q.w * (1 + zed / Math.hypot(ROTOR, zed)) / (1 + (zed / (ROTOR * 11)) ** 2) * (1 - fast) * smoothstep(-r, -R * 1.25, -R * 0.7) * smoothstep(-Math.abs(along), -9, -3)
      const beat = 1 + 0.35 * Math.sin(this.t * 163 + r) * Math.exp(-zed / ROTOR); out.x -= q.ux * s * beat; out.y -= q.uy * s * beat; out.z -= q.uz * s * beat; rough += s * 0.30 + q.w * 0.5 * (1 - fast) * Math.exp(-(((r - R) / 1.6) ** 2)) * Math.exp(-zed / 45)
    }
    if (fast > 0) {      // two vortices, one from each side of the rotor, turning against each other
      const half = ROTOR * Math.PI / 4, core = 0.9 + age * 0.09
      for (const side of [-1, 1]) {
        const x = X - q.rx * half * side, y = Y - q.ry * half * side, z = Z - q.rz * half * side, a = x * tx + y * ty + z * tz, px = x - tx * a, py = y - ty * a, pz = z - tz * a, r2 = px * px + py * py + pz * pz, v = side * q.g * fast * old / (6.283 * (r2 + core * core))
        out.x += (ty * pz - tz * py) * -v; out.y += (tz * px - tx * pz) * -v; out.z += (tx * py - ty * px) * -v; rough += Math.abs(v) * Math.sqrt(r2) * 0.45 + q.g * fast * old * 0.03 * Math.exp(-r2 / 9)
      }
    }
    if (rough > 0.02) { const s = 0.55, d = this.t * 5, n = (i: number) => noise(p.x * s + i * 31, p.y * s + d, p.z * s + i * 17) + 0.7 * noise(p.x * s * 3 + i * 13, p.y * s * 3 + d * 2, p.z * s * 3 + i * 7); out.x += rough * n(1); out.y += rough * n(2); out.z += rough * n(3) }
    if (below < 0 && hx * hx + hy * hy + hz * hz < 90) { const s = q.w * 0.5 * Math.exp(below / 3); out.x -= q.ux * s; out.y -= q.uy * s; out.z -= q.uz * s }      // drawn in from above
  }
}

/** Fans on the roof plant: [x, height, z] on the model, radius, speed of the exhaust. The models are in scripts/rooftop.py. */
const COND = [[-0.62, 1.52, 0, 0.42, 8], [0.62, 1.52, 0, 0.42, 8]], TOWER = [[0, 4.05, 0, 1.25, 11]], UNIT = [[0, 1.62, 0, 0.61, 9]], plant = { unit: UNIT, cond: COND, tower: TOWER }
export function fansOf(city: City): Fan[] {
  const out: Fan[] = []; for (const [k, list] of Object.entries(plant)) { const s = city.props[k]; if (s) for (let i = 0; i < s.length; i += 7) for (const [x, y, z, r, u] of list) { const c = Math.cos(s[i + 3]), n = Math.sin(s[i + 3]), q = s[i + 4]; out.push({ x: s[i] + (x * c + z * n) * q, y: s[i + 1] + y * q, z: s[i + 2] + (z * c - x * n) * q, r: r * q, u, seed: (i * 0.618) % 1 }) } } return out
}
