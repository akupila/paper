import * as THREE from 'three/webgpu'
import { T } from './tsl'
import { chosen } from './city'
import { uTime } from './env'
import { LANDMARKS, weather } from './weather'
const { Fn, If, vec2, vec3, float, abs, floor, fract, sin, mix, select, step, atan, fwidth, dot, max, normalize, uniform, smoothstep, length, exp } = T

/** What is on in the summer evening: a concert, a film on the lawn or the Bon dance. Null on other days. */
const place = LANDMARKS.find(l => ['stage', 'film', 'matsuri'].includes(l.model))
export const EVENT = weather === 'dusk' && place ? { kind: place.model as 'stage' | 'film' | 'matsuri', at: new THREE.Vector3(...place.at), yaw: place.yaw } : null
/** Dubai puts on everything at once: the fountains in the lake (this is their middle), lasers, and pictures all over the Burj Khalifa. */
export const LAKE = weather === 'dusk' && chosen === 'dubai' ? new THREE.Vector3(190, 0, 170) : null, BURJ = [-22, -2.6]
/** The two colours of the moment, shared by stage lights, lasers and the tower. */
export const uA = uniform(new THREE.Vector3(1, 0.16, 0.62)), uB = uniform(new THREE.Vector3(0.16, 0.36, 1))
/** Colour and strength of its light right now; src/show.ts keeps it going. */
export const uShow = uniform(new THREE.Vector3(1, 0.6, 0.3)), uBand = uniform(new THREE.Vector3(1, 0.6, 0.3))
export const front = EVENT ? new THREE.Vector3(Math.sin(EVENT.yaw), 0, Math.cos(EVENT.yaw)) : new THREE.Vector3()

/** Paris on the fourteenth of July: what the fireworks over the tower throw on the city at this moment. */
export const PARIS = weather === 'dusk' && chosen === 'paris', uFlash = uniform(new THREE.Vector3())

/** New York's police helicopter searches the streets in the evening: where its lamp is and which way it points. */
export const SEARCH = weather === 'dusk' && chosen === 'nyc', uSpotP = uniform(new THREE.Vector3(0, 400, 0)), uSpotD = uniform(new THREE.Vector3(0, -1, 0))

/** The light of the event on everything around it: one soft source, without shadows. */
export const eventLight = (p: any, n: any) => {
  const lake = LAKE && (() => { const d = vec3(LAKE.x, 14, LAKE.z).sub(p).toVar(); return mix(vec3(1, 0.74, 0.46), uA, 0.25).mul(max(dot(n, normalize(d)).mul(0.6).add(0.4), 0)).mul(exp(length(d).mul(-0.011))).mul(0.16).mul(smoothstep(90, 10, p.y)) })()
  const sky = PARIS && (() => { const d = vec3(0, 300, 12).sub(p).toVar(), r2 = dot(d, d); return uFlash.mul(max(dot(n, normalize(d)).mul(0.7).add(0.3), 0)).mul(float(26000).div(r2.add(90000))) })()
  const spot = SEARCH && (() => { const v = p.sub(uSpotP).toVar(), L = length(v).toVar(), c = dot(v, uSpotD).div(L); return vec3(0.82, 0.90, 1).mul(smoothstep(0.9983, 0.9992, c)).mul(max(dot(n, v).div(L).negate(), 0)).mul(1.5).mul(float(420).div(L.add(120)).min(2.6)) })()
  const all = [EVENT && around(p, n), lake, sky, spot].filter(Boolean); return all.reduce((a, b) => a.add(b))
}
const around = (p: any, n: any) => {
  const e = EVENT!, at = (f: number, y: number) => vec3(e.at.x + front.x * f, e.at.y + y, e.at.z + front.z * f), wrap = (d: any, k = 0.6) => max(dot(n, normalize(d)).mul(k).add(1 - k), 0), F = vec3(front.x, 0, front.z)
  if (e.kind === 'stage') {
    const d = at(1, 8.5).sub(p).toVar(), r2 = dot(d, d), ahead = smoothstep(-0.05, 0.45, dot(normalize(d).negate(), F)).mul(0.88).add(0.12), b = at(-5, 7).sub(p).toVar()
    return uShow.mul(wrap(d).mul(ahead).div(r2.add(210)).mul(400).mul(smoothstep(130, 60, length(d)))).add(uBand.mul(wrap(b).div(dot(b, b).add(22)).mul(9).mul(smoothstep(11.5, 8.5, length(b)))))
  }
  if (e.kind === 'film') { const d = at(0.5, 6).sub(p).toVar(), ahead = smoothstep(0, 0.5, dot(normalize(d).negate(), F)); return uShow.mul(wrap(d).mul(ahead).div(dot(d, d).add(70)).mul(55).mul(smoothstep(110, 50, length(d)))) }
  const d = at(0, 5.2).sub(p).toVar(), r = length(d.xz); return uShow.mul(wrap(vec3(d.x.mul(0.25), max(d.y, 0.5).mul(1.6), d.z.mul(0.25)), 0.5).mul(smoothstep(33, 20, r).mul(0.20).add(float(1.6).div(r.mul(r).add(30)))).mul(smoothstep(14, 6, p.y)))
}

/** The display on the Burj Khalifa: strings of light on its fins, drawn as points from close by and as a picture from afar. Five programmes of sixteen seconds. */
export const ledWall = Fn(([col, P, n]: any) => {
  const out = vec3(col).toVar(), d = P.xz.sub(vec2(BURJ[0], BURJ[1])).toVar()
  If(length(d).lessThan(72).and(P.y.greaterThan(14)).and(abs(n.y).lessThan(0.6)), () => {
    const t = uTime, y = P.y, A = atan(d.y, d.x).div(6.28319).toVar(), h = P.x.mul(n.z).sub(P.z.mul(n.x)), g = vec2(h.div(1.4), y.div(1.6)).toVar(), f = max(fwidth(g.x), fwidth(g.y)), q = abs(fract(g).sub(0.5)), cell = floor(vec2(A.mul(120), y.div(3.2)))
    const point = smoothstep(0.24, 0.12, length(q)).mul(5), fins = abs(fract(h.div(5.6)).sub(0.5)).mul(0.9).add(0.45), floors = smoothstep(0.05, 0.14, abs(fract(y.div(42)).sub(0.5))).mul(0.6).add(0.4), k = mix(point, float(0.42).mul(fins).mul(floors), smoothstep(0.25, 0.8, f)), s = floor(t.div(16)).mod(5), u = fract(t.div(16))
    const rise = sin(y.mul(0.045).sub(t.mul(2.6))).mul(0.5).add(0.5), kal = sin(abs(fract(A.mul(6)).sub(0.5)).mul(14).add(y.mul(0.05)).sub(t.mul(1.8))).mul(sin(y.mul(0.032).add(t.mul(1.1)))).mul(0.5).add(0.5)
    const spark = step(0.86, fract(sin(dot(cell.add(floor(t.mul(7))), vec2(12.9898, 78.233))).mul(43758.5))), bar = floor(A.mul(24)), level = abs(sin(bar.mul(2.3).add(t.mul(2.2)))).mul(0.55).add(abs(sin(bar.mul(5.1).sub(t.mul(3.1)))).mul(0.3)).add(0.1), eq = step(y.div(800), level)
    const spiral = smoothstep(0.42, 0.5, fract(A.add(y.div(260)).sub(t.mul(0.28)))).mul(smoothstep(1, 0.62, fract(A.add(y.div(260)).sub(t.mul(0.28)))))
    const c = select(s.equal(0), mix(uA, uB, rise).mul(rise.mul(1.1).add(0.25)), select(s.equal(1), mix(uB, uA, smoothstep(0.35, 0.65, kal)).mul(kal.mul(1.2).add(0.1)), select(s.equal(2), vec3(1, 0.9, 0.78).mul(spark.mul(3)).add(uB.mul(0.22)), select(s.equal(3), mix(uB, uA, y.div(800)).mul(eq.mul(1.2).add(0.05)), uA.mul(spiral.mul(1.7)).add(uB.mul(0.16))))))
    const cut = smoothstep(0, 0.03, u).mul(smoothstep(1, 0.97, u))      // a dark beat between programmes
    out.assign(out.mul(0.85).add(mix(vec3(dot(c, vec3(0.3, 0.5, 0.2))), c, 0.85).mul(k).mul(cut).mul(0.62)))
  })
  return out
})
