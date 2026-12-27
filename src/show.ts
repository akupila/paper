import * as THREE from 'three/webgpu'
import { T } from './tsl'
import { uTime } from './env'
import { vnoise } from './noise'
import { motes } from './particles'
import { WX, LAMP } from './weather'
import { EVENT, front, uShow, uBand } from './event'
import type { City } from './world'
const { Fn, vec2, vec3, vec4, float, attribute, varying, cameraPosition, normalize, cross, max, min, abs, exp, pow, mix, select, smoothstep, length, clamp, sin, cos, fract, uv } = T

const sceneZ = () => float(0.05).div(max(motes.depth.sample(T.screenUV).x, 1e-7))
const quads = (A: number[], B: number[], per = 1) => {
  const g = new THREE.InstancedBufferGeometry(), P: number[] = [], I: number[] = []
  for (let k = 0; k < per; k++) { for (const [x, y] of [[-1, 0], [1, 0], [1, 1], [-1, 1]]) P.push(x, y, k); I.push(k * 4, k * 4 + 1, k * 4 + 2, k * 4, k * 4 + 2, k * 4 + 3) }
  g.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); g.setIndex(I); g.setAttribute('iA', new THREE.InstancedBufferAttribute(new Float32Array(A), 4)); g.setAttribute('iB', new THREE.InstancedBufferAttribute(new Float32Array(B), 4)); g.instanceCount = A.length / 4; return g
}
const glow = () => new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false, depthTest: false, blending: THREE.AdditiveBlending, fog: false, side: THREE.DoubleSide })
const add = (g: THREE.BufferGeometry, m: THREE.Material) => { const o = new THREE.Mesh(g, m); o.frustumCulled = false; motes.scene.add(o) }

/** The palettes a light desk would run through, a few bars each. */
const LOOKS = [[[1.0, 0.16, 0.62], [0.16, 0.36, 1.0]], [[1.0, 0.52, 0.14], [1.0, 0.16, 0.10]], [[0.12, 0.75, 1.0], [0.55, 0.20, 1.0]], [[1.0, 0.86, 0.62], [0.20, 0.45, 1.0]]].map(l => l.map(c => new THREE.Vector3(...c)))
const uA = T.uniform(LOOKS[0][0].clone()), uB = T.uniform(LOOKS[0][1].clone())

/** A screen: a picture that moves, `w` by `h` metres, its lower edge at height y and `back` metres behind the front of the model. */
function screen(scene: THREE.Scene, x: number, y: number, back: number, w: number, h: number, picture: (u: any) => any) {
  const m = new THREE.MeshBasicNodeMaterial({ fog: false }); m.colorNode = picture(uv()); const o = new THREE.Mesh(new THREE.PlaneGeometry(w, h), m), e = EVENT!
  o.position.set(e.at.x + Math.cos(e.yaw) * x - front.x * back, e.at.y + y + h / 2, e.at.z - Math.sin(e.yaw) * x - front.z * back); o.rotation.y = e.yaw; scene.add(o)
}
const aurora = Fn(([u]: any) => {      // slow curtains of the two colours of the moment
  const t = uTime.mul(0.35), a = sin(u.x.mul(5).add(t).add(sin(u.y.mul(3).sub(t.mul(1.7))))).mul(0.5).add(0.5), y = u.y.sub(0.5).sub(sin(u.x.mul(7).add(t.mul(2.1))).mul(0.18)), b = exp(y.mul(y).mul(-14)), px = smoothstep(0.5, 0.2, abs(fract(u.mul(vec2(160, 90))).sub(0.5)).x)
  return mix(uB, uA, a).mul(b.mul(2.6).add(0.12)).mul(px.mul(0.25).add(0.75))
})
/** An old film of the sea at sunset: three shots, cut every nine seconds. */
const film = Fn(([u]: any) => {
  const t = uTime, shot = T.floor(t.div(9)).mod(3), q = u.sub(0.5).mul(vec2(1.77, 1)).toVar(), pan = fract(t.div(9)).sub(0.5).mul(0.12), sun = vec2(select(shot.equal(1), -0.35, 0.22).add(pan), select(shot.equal(1), 0.10, 0.02)), hz = select(shot.equal(1), -0.02, select(shot.equal(2), -0.30, -0.12))
  const d = length(q.sub(sun)), g = exp(d.mul(-2.4)), sky = mix(vec3(0.10, 0.17, 0.36), vec3(1.35, 0.62, 0.20), g).add(vec3(2.4, 1.9, 1.1).mul(smoothstep(0.085, 0.075, d))), cloud = smoothstep(0.52, 0.8, vnoise(q.mul(vec2(3, 11)).add(vec2(t.mul(0.05), shot.mul(7)))))
  const dy = hz.sub(q.y).toVar(), wave = vnoise(vec2(q.x.div(max(dy, 0.01)).mul(1.4), float(1).div(max(dy, 0.012)).add(t.mul(1.1)))), path = exp(abs(q.x.sub(sun.x)).mul(-7)).mul(smoothstep(0.45, 0.8, wave)), sea = vec3(0.05, 0.10, 0.19).mul(wave.mul(0.8).add(0.6)).add(vec3(2.0, 1.15, 0.5).mul(path))
  const land = smoothstep(0, 0.006, q.y.sub(hz).sub(vnoise(vec2(q.x.mul(5).add(shot.mul(9)), 1)).mul(0.24).mul(smoothstep(0.05, 0.6, abs(q.x.sub(sun.x)))).sub(0.01)))
  const boat = shot.equal(2).and(abs(q.x.add(0.25).sub(pan.mul(2))).lessThan(q.y.sub(hz).oneMinus().sub(0.80).mul(0.42))).and(q.y.greaterThan(hz.add(0.02)))
  const c = mix(sea, mix(vec3(0.035, 0.04, 0.05), sky.add(vec3(0.75, 0.26, 0.12).mul(cloud).mul(g.add(0.15))), land), smoothstep(-0.002, 0.002, dy.negate()))
  return select(boat, vec3(0.05, 0.05, 0.06), c).mul(1.7)
})

/** Moving heads: a soft shaft of light each, in the haze over the stage. */
function heads() {
  const A: number[] = [], B: number[] = [], e = EVENT!, c = Math.cos(e.yaw), s = Math.sin(e.yaw), put = (x: number, y: number, back: number, k: number, up: number) => { A.push(e.at.x + c * x - front.x * back, e.at.y + y, e.at.z - s * x - front.z * back, k); B.push(up, x / 9, 0, 0) }
  for (let i = 0; i < 10; i++) put(-8 + i * 16 / 9, 9.5, 0.3, i, 0); for (let i = 0; i < 8; i++) put(-7 + i * 2, 2.2, 9.6, i + 20, 1); for (const x of [-9.4, 9.4]) for (let i = 0; i < 2; i++) put(x, 11.2, 0.4 + i * 9, i + (x > 0 ? 31 : 41), 2)
  const m = glow(), vQ = varying(vec3(0)), vI = varying(vec3(0)), vZ = varying(float(0))
  m.vertexNode = Fn(() => {
    const a = attribute('iA', 'vec4'), b = attribute('iB', 'vec4'), p = attribute('position', 'vec3'), t = uTime, f = vec3(front.x, 0, front.z), r = vec3(c, 0, -s), beat = t.mul(3.1416 / 2)
    const swing = sin(beat.mul(0.5).add(a.w.mul(0.55))).mul(0.42).add(b.y.mul(0.55)), tilt = select(b.x.lessThan(0.5), sin(beat.mul(0.35).add(a.w.mul(0.3))).mul(0.22).sub(0.12), select(b.x.lessThan(1.5), sin(beat.mul(0.4).sub(a.w.mul(0.4))).mul(0.16).add(0.36), sin(beat.mul(0.22).add(a.w)).mul(0.35).add(0.95)))
    const dir = normalize(f.mul(cos(tilt)).add(vec3(0, 1, 0).mul(sin(tilt))).add(r.mul(swing))), L = select(b.x.greaterThan(1.5), 120, 62), axis = a.xyz.add(dir.mul(p.y.mul(L))).toVar(), side = normalize(cross(dir, cameraPosition.sub(axis))), wide = max(p.y.mul(L).mul(0.034).add(0.16), length(cameraPosition.sub(axis)).mul(0.0022))
    const W = axis.add(side.mul(p.x).mul(wide)), clip = T.cameraProjectionMatrix.mul(T.cameraViewMatrix).mul(vec4(W, 1)).toVar(), far = length(cameraPosition.sub(a.xyz)), toward = max(T.dot(dir, normalize(cameraPosition.sub(a.xyz))), 0)
    const on = smoothstep(-0.55, 0.1, sin(beat.mul(0.25).add(T.floor(a.w.div(10)).mul(2.1)))).mul(0.85).add(0.15)
    vQ.assign(vec3(p.xy, L)); vZ.assign(clip.w); vI.assign(mix(uA, uB, a.w.mod(2)).mul(on).mul(pow(toward, 3).mul(2.2).add(0.8)).mul(exp(far.mul(-0.0011)))); return clip
  })()
  m.colorNode = Fn(() => {
    const soft = clamp(sceneZ().sub(vZ).div(1.2), 0, 1), u = vQ.y, k = exp(vQ.x.mul(vQ.x).mul(-4.5)).mul(smoothstep(1, 0.7, abs(vQ.x))).mul(pow(float(1).sub(u), 1.7)).div(u.mul(9).add(0.55)).mul(vnoise(vec2(u.mul(vQ.z).mul(0.35).sub(uTime.mul(0.5)), vZ.mul(0.08))).mul(0.6).add(0.6))
    return vec4(vI.mul(k).mul(soft).mul(1.15).mul(vec3(...LAMP)), 1)
  })()
  add(quads(A, B), m)
}

/** The fountains: rows of jets that dance, each a lit column of spray with its reflection in the lake. */
function fountains(city: City) {
  const src = city.props.jet; if (!src?.length) return
  const A: number[] = [], B: number[] = []; for (let i = 0; i < src.length; i += 7) { A.push(src[i], 0.05, src[i + 2], src[i + 3]); B.push(src[i + 5], (i * 0.618) % 1, 0, 0) }
  const m = glow(), vQ = varying(vec4(0)), vI = varying(vec3(0)), vZ = varying(vec3(0))
  m.vertexNode = Fn(() => {
    const a = attribute('iA', 'vec4'), b = attribute('iB', 'vec4'), p = attribute('position', 'vec3'), t = uTime, mirror = p.z.greaterThan(0.5), ph = a.w
    // three movements of 16 s that run into each other: a wave round the arc, everybody together, and the oarsmen swaying
    const s = fract(t.div(48)).mul(3), w0 = max(smoothstep(1.12, 0.9, s), smoothstep(2.88, 3, s)), w1 = smoothstep(0.88, 1, s).mul(smoothstep(2.1, 1.9, s)), w2 = smoothstep(1.9, 2.1, s).mul(smoothstep(3, 2.88, s))
    const wave = pow(sin(ph.mul(4).sub(t.mul(0.9))).mul(0.5).add(0.5), 2).mul(24).add(5), all = pow(abs(sin(t.mul(0.42))), 1.5).mul(34).add(4), oar = sin(t.mul(0.8).add(ph.mul(2))).mul(4).add(17)
    const arc = wave.mul(w0).add(all.mul(w1)).add(oar.mul(w2)), ring = sin(t.mul(0.6)).mul(9).add(20), burst = fract(t.div(12).add(b.y.mul(0.12))), high = smoothstep(0, 0.16, burst).mul(smoothstep(0.42, 0.2, burst)).mul(92).add(1)
    const H = select(b.x.lessThan(0.5), arc, select(b.x.lessThan(1.5), ring, high)).toVar(), lean = select(b.x.lessThan(0.5), sin(t.mul(0.8).add(ph.mul(2))).mul(0.40).mul(w2), select(b.x.lessThan(1.5), 0.32, 0)), out = vec3(cos(ph), 0, sin(ph).negate())
    const u = p.y, y = u.mul(H), base = a.xyz.add(out.mul(lean.mul(y))).add(vec3(-0.42, 0, -0.9).mul(u.mul(u).mul(H).mul(0.05))).add(vec3(0, 1, 0).mul(select(mirror, y.negate(), y))).toVar()
    const to = cameraPosition.sub(base), side = normalize(vec3(to.z, 0, to.x.negate())), far = length(to), wide = max(u.mul(H).mul(0.052).add(0.34), far.mul(0.0014)), W = base.add(side.mul(p.x).mul(wide)), clip = T.cameraProjectionMatrix.mul(T.cameraViewMatrix).mul(vec4(W, 1)).toVar()
    const cut = cameraPosition.y.div(max(cameraPosition.y.sub(W.y), 0.01)), F = pow(float(1).sub(clamp(cameraPosition.y.div(far), 0, 1)), 3).mul(0.7).add(0.06)
    vQ.assign(vec4(p.xy, H, b.y)); vZ.assign(vec3(clip.w, select(mirror, 1, 0), cut)); vI.assign(vec3(1, 0.80, 0.55).mul(exp(far.mul(-0.0006))).mul(float(0.28).div(wide.mul(0.7).add(0.28)).add(0.35)).mul(select(mirror, F, 1))); return clip
  })()
  m.colorNode = Fn(() => {
    const u = vQ.y, H = vQ.z, z = sceneZ(), water = vZ.x.mul(vZ.z), soft = select(vZ.y.greaterThan(0.5), smoothstep(0.035, 0.01, abs(z.sub(water)).div(water)), clamp(z.sub(vZ.x).add(0.6).div(1.2), 0, 1))
    const up = u.mul(H).mul(0.55), n = vnoise(vec2(vQ.x.mul(1.7).add(vQ.w.mul(50)), up.sub(uTime.mul(6)))).mul(0.65).add(vnoise(vec2(vQ.x.mul(4).add(vQ.w.mul(90)), up.mul(2.3).sub(uTime.mul(9)))).mul(0.45))
    const body = exp(vQ.x.mul(vQ.x).mul(mix(7, 3, u))).reciprocal().mul(smoothstep(1, 0.65, abs(vQ.x))), top = smoothstep(1, 0.72, u.add(n.mul(0.22))), light = mix(2.8, 0.75, pow(u, 0.6))
    return vec4(vI.mul(body).mul(top).mul(n.add(0.25)).mul(light).mul(vec3(...LAMP)), 1)
  })()
  add(quads(A, B, 2), m)
}

/** Sets up whatever is on tonight. */
export function makeShow(scene: THREE.Scene, city: City) {
  const e = EVENT; if (!e || !WX.lamps) return { update(_t: number) {} }
  if (e.kind === 'stage') { heads(); screen(scene, 0, 3.6, 10.2, 12.8, 5, u => aurora(u)); for (const x of [-12.3, 12.3]) screen(scene, x, 4.2, 2.58, 4.8, 3.2, u => aurora(u.mul(vec2(0.45, 1)).add(vec2(x > 0 ? 0.55 : 0, 0)))) }
  if (e.kind === 'film') screen(scene, 0, 2.4, -0.02, 12.4, 7, u => film(u))
  if (e.kind === 'fountain') { fountains(city); const j = city.props.jet; if (j?.length) { let x = 0, z = 0; for (let i = 0; i < j.length; i += 7) { x += j[i]; z += j[i + 2] } e.at.set(x * 7 / j.length, 0, z * 7 / j.length) } }
  const tmp = new THREE.Vector3()
  return {
    update(t: number) {
      if (e.kind === 'stage') {      // eight seconds a look, half a second to change, and a pulse on every other beat
        const k = t / 8, i = Math.floor(k), f = Math.min(1, (k - i) * 16), a = LOOKS[i % 4], b = LOOKS[(i + 3) % 4], pulse = 0.78 + 0.22 * Math.pow(0.5 + 0.5 * Math.cos(t * Math.PI * 2), 3)
        uA.value.lerpVectors(b[0], a[0], f); uB.value.lerpVectors(b[1], a[1], f); uShow.value.lerpVectors(uA.value, uB.value, 0.35 + 0.25 * Math.sin(t * 0.7)).addScalar(0.16).multiplyScalar(pulse); uBand.value.copy(uB.value).multiplyScalar(0.5).add(tmp.set(0.75, 0.55, 0.38))
      } else if (e.kind === 'film') { const s = Math.floor(t / 9) % 3; uShow.value.set(0.95, 0.68, 0.50).multiplyScalar([1, 1.2, 0.72][s] * (0.94 + 0.06 * Math.sin(t * 5.3) * Math.sin(t * 2.1))) }
      else if (e.kind === 'matsuri') uShow.value.set(1, 0.55, 0.25)
      else uShow.value.set(1, 0.74, 0.46)
    },
  }
}
