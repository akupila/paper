import * as THREE from 'three/webgpu'
import { T } from './tsl'
import { chosen } from './city'
import { LANDMARKS, weather } from './weather'
const { vec3, float, dot, max, normalize, uniform, smoothstep, length, exp } = T

/** What is on in the summer evening: a concert, a film on the lawn, the Bon dance, or the fountains of Dubai. Null on other days. */
const place = LANDMARKS.find(l => ['stage', 'film', 'matsuri'].includes(l.model))
export const EVENT = weather !== 'dusk' ? null : place ? { kind: place.model as 'stage' | 'film' | 'matsuri', at: new THREE.Vector3(...place.at), yaw: place.yaw } : chosen === 'dubai' ? { kind: 'fountain' as const, at: new THREE.Vector3(202, 0, 165), yaw: 0 } : null
/** Colour and strength of its light right now; src/show.ts keeps it going. */
export const uShow = uniform(new THREE.Vector3(1, 0.6, 0.3)), uBand = uniform(new THREE.Vector3(1, 0.6, 0.3))
export const front = EVENT ? new THREE.Vector3(Math.sin(EVENT.yaw), 0, Math.cos(EVENT.yaw)) : new THREE.Vector3()

/** The light of the event on everything around it: one soft source, without shadows. */
export const eventLight = (p: any, n: any) => {
  const e = EVENT!, at = (f: number, y: number) => vec3(e.at.x + front.x * f, e.at.y + y, e.at.z + front.z * f), wrap = (d: any, k = 0.6) => max(dot(n, normalize(d)).mul(k).add(1 - k), 0), F = vec3(front.x, 0, front.z)
  if (e.kind === 'stage') {
    const d = at(1, 8.5).sub(p).toVar(), r2 = dot(d, d), ahead = smoothstep(-0.05, 0.45, dot(normalize(d).negate(), F)).mul(0.88).add(0.12), b = at(-5, 7).sub(p).toVar()
    return uShow.mul(wrap(d).mul(ahead).div(r2.add(210)).mul(400).mul(smoothstep(130, 60, length(d)))).add(uBand.mul(wrap(b).div(dot(b, b).add(22)).mul(9).mul(smoothstep(11.5, 8.5, length(b)))))
  }
  if (e.kind === 'film') { const d = at(0.5, 6).sub(p).toVar(), ahead = smoothstep(0, 0.5, dot(normalize(d).negate(), F)); return uShow.mul(wrap(d).mul(ahead).div(dot(d, d).add(70)).mul(55).mul(smoothstep(110, 50, length(d)))) }
  if (e.kind === 'matsuri') { const d = at(0, 5.2).sub(p).toVar(), r = length(d.xz); return uShow.mul(wrap(vec3(d.x.mul(0.25), max(d.y, 0.5).mul(1.6), d.z.mul(0.25)), 0.5).mul(smoothstep(33, 20, r).mul(0.20).add(float(1.6).div(r.mul(r).add(30)))).mul(smoothstep(14, 6, p.y))) }
  const d = at(0, 14).sub(p).toVar(); return uShow.mul(wrap(d).mul(exp(length(d).mul(-0.011))).mul(0.16).mul(smoothstep(90, 10, p.y)))
}
