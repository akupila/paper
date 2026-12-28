import * as THREE from 'three/webgpu'
import { T } from './tsl'
import { uTime } from './env'
import { vnoise } from './noise'
import { motes } from './particles'
import { WX, LAMP, LANDMARKS } from './weather'
import { EVENT, LAKE, BURJ, front, uShow, uBand, uFlash, uA, uB } from './event'
import { glow } from './glow'
import type { City } from './world'
import type { Models } from './props'
const { Fn, vec2, vec3, vec4, float, attribute, varying, cameraPosition, normalize, cross, max, min, abs, exp, pow, mix, select, smoothstep, length, clamp, sin, cos, fract, uv } = T

const sceneZ = () => float(0.05).div(max(motes.depth.sample(T.screenUV).x, 1e-7))
const quads = (A: number[], B: number[], per = 1) => {
  const g = new THREE.InstancedBufferGeometry(), P: number[] = [], I: number[] = []
  for (let k = 0; k < per; k++) { for (const [x, y] of [[-1, 0], [1, 0], [1, 1], [-1, 1]]) P.push(x, y, k); I.push(k * 4, k * 4 + 1, k * 4 + 2, k * 4, k * 4 + 2, k * 4 + 3) }
  g.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); g.setIndex(I); g.setAttribute('iA', new THREE.InstancedBufferAttribute(new Float32Array(A), 4)); g.setAttribute('iB', new THREE.InstancedBufferAttribute(new Float32Array(B), 4)); g.instanceCount = A.length / 4; return g
}
const additive = () => new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false, depthTest: false, blending: THREE.AdditiveBlending, fog: false, side: THREE.DoubleSide })
const add = (g: THREE.BufferGeometry, m: THREE.Material) => { const o = new THREE.Mesh(g, m); o.frustumCulled = false; motes.scene.add(o) }

/** The palettes a light desk would run through, a few bars each. */
const LOOKS = [[[1.0, 0.16, 0.62], [0.16, 0.36, 1.0]], [[1.0, 0.52, 0.14], [1.0, 0.16, 0.10]], [[0.12, 0.75, 1.0], [0.55, 0.20, 1.0]], [[1.0, 0.86, 0.62], [0.20, 0.45, 1.0]]].map(l => l.map(c => new THREE.Vector3(...c)))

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
  const m = additive(), vQ = varying(vec3(0)), vI = varying(vec3(0)), vZ = varying(float(0))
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
  /** The plane in the shaft of a lamp takes its colour. */
  return (t: number) => {
    const p = glow.at, beat = t * Math.PI / 2; if (Math.hypot(p.x - e.at.x, p.y - e.at.y, p.z - e.at.z) > 150) return
    for (let i = 0; i < A.length; i += 4) {
      const w = A[i + 3], up = B[i], swing = Math.sin(beat * 0.5 + w * 0.55) * 0.42 + B[i + 1] * 0.55, tilt = up < 0.5 ? Math.sin(beat * 0.35 + w * 0.3) * 0.22 - 0.12 : up < 1.5 ? Math.sin(beat * 0.4 - w * 0.4) * 0.16 + 0.36 : Math.sin(beat * 0.22 + w) * 0.35 + 0.95
      D.set(front.x * Math.cos(tilt) + c * swing, Math.sin(tilt), front.z * Math.cos(tilt) - s * swing).normalize(); const vx = p.x - A[i], vy = p.y - A[i + 1], vz = p.z - A[i + 2], along = vx * D.x + vy * D.y + vz * D.z; if (along < 0.5) continue
      const r = Math.sqrt(Math.max(0, vx * vx + vy * vy + vz * vz - along * along)) / (along * 0.034 + 0.3), k = Math.exp(-r * r * 1.6) + 0.02, h = w % 2 < 0.5 ? uA.value : uB.value, q = 2600 * k; if (r < 6) glow.add(A[i], A[i + 1], A[i + 2], h.x * q, h.y * q, h.z * q, 9)
    }
  }
}
const D = new THREE.Vector3()

/** The fountains: rows of jets that dance, each a lit column of spray with its reflection in the lake. */
function fountains(city: City) {
  const src = city.props.jet; if (!src?.length) return
  const A: number[] = [], B: number[] = []; for (let i = 0; i < src.length; i += 7) { A.push(src[i], 0.05, src[i + 2], src[i + 3]); B.push(src[i + 5], (i * 0.618) % 1, 0, 0) }
  const m = additive(), vQ = varying(vec4(0)), vI = varying(vec3(0)), vZ = varying(vec3(0))
  m.vertexNode = Fn(() => {
    const a = attribute('iA', 'vec4'), b = attribute('iB', 'vec4'), p = attribute('position', 'vec3'), t = uTime, mirror = p.z.greaterThan(0.5), ph = a.w
    // three movements of 16 s that run into each other: a wave round the arc, everybody together, and the oarsmen swaying
    const s = fract(t.div(48)).mul(3), w0 = max(smoothstep(1.12, 0.9, s), smoothstep(2.88, 3, s)), w1 = smoothstep(0.88, 1, s).mul(smoothstep(2.1, 1.9, s)), w2 = smoothstep(1.9, 2.1, s).mul(smoothstep(3, 2.88, s))
    const wave = pow(sin(ph.mul(4).sub(t.mul(0.9))).mul(0.5).add(0.5), 2).mul(24).add(5), all = pow(abs(sin(t.mul(0.42))), 1.5).mul(34).add(4), oar = sin(t.mul(0.8).add(ph.mul(2))).mul(4).add(17)
    const arc = wave.mul(w0).add(all.mul(w1)).add(oar.mul(w2)), ring = sin(t.mul(0.6)).mul(9).add(20), burst = fract(t.div(12).add(b.y.mul(0.12))), high = smoothstep(0, 0.16, burst).mul(smoothstep(0.42, 0.2, burst)).mul(92).add(1)
    const H = select(b.x.lessThan(0.5), arc, select(b.x.lessThan(1.5), ring, high)).toVar(), lean = select(b.x.lessThan(0.5), sin(t.mul(0.8).add(ph.mul(2))).mul(0.40).mul(w2), select(b.x.lessThan(1.5), 0.32, 0)), out = vec3(cos(ph), 0, sin(ph).negate())
    const u = p.y, y = u.mul(H), base = a.xyz.add(out.mul(lean.mul(y))).add(vec3(-0.42, 0, -0.9).mul(u.mul(u).mul(H).mul(0.05))).add(vec3(0, 1, 0).mul(select(mirror, y.negate(), y))).toVar()
    const to = cameraPosition.sub(base), side = normalize(vec3(to.z, 0, to.x.negate())), far = length(to), wide = max(u.mul(H).mul(0.052).add(0.34), far.mul(0.0014)), W = base.add(side.mul(p.x).mul(wide)), clip = T.cameraProjectionMatrix.mul(T.cameraViewMatrix).mul(vec4(W, 1)).toVar()
    const F = pow(float(1).sub(clamp(cameraPosition.y.div(far), 0, 1)), 3).mul(0.7).add(0.06)
    vQ.assign(vec4(p.xy, H, b.y)); vZ.assign(vec3(clip.w, select(mirror, 1, 0), W.y)); vI.assign(mix(vec3(1, 0.80, 0.55), select(b.x.lessThan(0.5), uB, uA).add(0.25), 0.42).mul(exp(far.mul(-0.0006))).mul(float(0.28).div(wide.mul(0.7).add(0.28)).add(0.35)).mul(select(mirror, F, 1))); return clip
  })()
  m.colorNode = Fn(() => {
    // a jet is hidden by whatever stands in front of it; its reflection shows only where the eye really meets the lake, 1.8 m below the streets
    const u = vQ.y, H = vQ.z, z = sceneZ(), water = vZ.x.mul(cameraPosition.y.add(1.8)).div(max(cameraPosition.y.sub(vZ.z), 0.01)), soft = select(vZ.y.greaterThan(0.5), smoothstep(0.014, 0.006, abs(z.sub(water)).div(water)), clamp(z.sub(vZ.x).add(0.6).div(1.2), 0, 1))
    const up = u.mul(H).mul(0.55), n = vnoise(vec2(vQ.x.mul(1.7).add(vQ.w.mul(50)), up.sub(uTime.mul(6)))).mul(0.65).add(vnoise(vec2(vQ.x.mul(4).add(vQ.w.mul(90)), up.mul(2.3).sub(uTime.mul(9)))).mul(0.45))
    const body = exp(vQ.x.mul(vQ.x).mul(mix(7, 3, u))).reciprocal().mul(smoothstep(1, 0.65, abs(vQ.x))), top = smoothstep(1, 0.72, u.add(n.mul(0.22))), light = mix(2.8, 0.75, pow(u, 0.6))
    return vec4(vI.mul(body).mul(top).mul(soft).mul(n.add(0.25)).mul(light).mul(vec3(...LAMP)), 1)
  })()
  add(quads(A, B, 2), m)
}

/** Lasers: a few fans of thin beams from the terraces of the Burj Khalifa and the corners of the stage. They open, close and sweep slowly, for half of every forty seconds. */
const lasersOn = (t: number) => { const u = t % 40; return THREE.MathUtils.smoothstep(u, 4, 7) * (1 - THREE.MathUtils.smoothstep(u, 23, 27)) }, uLaser = T.uniform(0)
function lasers() {
  const N = 5, SEG = 14, A: number[] = [], B: number[] = [], put = (x: number, y: number, z: number, yaw: number, id: number, park: number) => { for (let k = 0; k < N; k++) { A.push(x, y, z, yaw); B.push(k - (N - 1) / 2, id, park, 0) } }
  // height, reach and bearing of the terraces they stand on
  ;[[405, 26, 305], [520, 26, 186], [605, 16, 68]].forEach(([y, r, b], i) => { const a = b * Math.PI / 180; put(BURJ[0] + Math.sin(a) * r, y + 1.5, BURJ[1] - Math.cos(a) * r, a, i, 0) })
  if (EVENT) { const c = Math.cos(EVENT.yaw), s = Math.sin(EVENT.yaw), a = Math.PI - EVENT.yaw; for (const [i, x] of [-9.5, 9.5].entries()) put(EVENT.at.x + c * x, EVENT.at.y + 12.2, EVENT.at.z - s * x, a, i + 20, 1) }
  const g = new THREE.InstancedBufferGeometry(), P: number[] = [], I: number[] = []; for (let k = 0; k <= SEG; k++) { P.push(-1, (k / SEG) ** 2, 0, 1, (k / SEG) ** 2, 0); if (k < SEG) I.push(k * 2, k * 2 + 1, k * 2 + 3, k * 2, k * 2 + 3, k * 2 + 2) }
  g.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); g.setIndex(I); g.setAttribute('iA', new THREE.InstancedBufferAttribute(new Float32Array(A), 4)); g.setAttribute('iB', new THREE.InstancedBufferAttribute(new Float32Array(B), 4)); g.instanceCount = A.length / 4
  const m = additive(), vQ = varying(vec3(0)), vI = varying(vec3(0)), vZ = varying(float(0))
  m.vertexNode = Fn(() => {
    const a = attribute('iA', 'vec4'), b = attribute('iB', 'vec4'), p = attribute('position', 'vec3'), t = uTime, wide = T.floor(t.div(8)).mod(2).equal(0), park = b.z.greaterThan(0.5), k = b.x, id = b.y      // the same sums as in `strike` below
    const yaw = a.w.add(select(wide, k.mul(sin(t.mul(0.4).add(id)).mul(0.09).add(0.12)), k.mul(0.05).add(sin(t.mul(0.28).add(id.mul(0.9))).mul(0.6)))), pitch = select(wide, sin(t.mul(0.28).add(id.mul(0.9))).mul(0.10), k.mul(0.03)).add(select(park, 0.42, 0.05))
    const dir = vec3(sin(yaw).mul(cos(pitch)), sin(pitch), cos(yaw).mul(cos(pitch)).negate()), L = select(park, 700, 1900), axis = a.xyz.add(dir.mul(p.y.mul(L))).toVar(), to = cameraPosition.sub(axis), far = length(to), W = axis.add(normalize(cross(dir, to)).mul(p.x).mul(max(far.mul(0.0024), 0.08)))
    const flash = uLaser, clip = T.cameraProjectionMatrix.mul(T.cameraViewMatrix).mul(vec4(W, 1)).toVar(), mu = T.dot(dir, to.div(far))
    const c = select(id.mod(3).lessThan(0.5), vec3(0.10, 1, 0.22), select(id.mod(3).lessThan(1.5), uA, uB))
    vQ.assign(vec3(p.x, p.y.mul(L), id.add(k.mul(0.37)))); vZ.assign(clip.w); vI.assign(c.mul(flash).mul(mu.mul(mu).mul(select(mu.greaterThan(0), 1.6, 0.4)).add(0.7)).mul(exp(p.y.mul(L).div(-800))).mul(min(float(0.08).div(far.mul(0.0024)).add(0.4), 1))); return clip
  })()
  m.colorNode = Fn(() => {
    const soft = clamp(sceneZ().sub(vZ).div(1.5), 0, 1), x = vQ.x, haze = vnoise(vec2(vQ.y.mul(0.035).sub(uTime.mul(0.5)), vQ.z.mul(9))).mul(0.8).add(0.45)
    return vec4(vI.mul(exp(x.mul(x).mul(-7)).mul(1.35).add(exp(x.mul(x).mul(-2.5)).mul(0.22))).mul(smoothstep(1, 0.75, abs(x))).mul(haze).mul(soft).mul(0.55), 1)
  })()
  add(g, m)
  /** Where the beams are at this moment, for the light they throw on the plane. */
  return (t: number) => {
    const on = uLaser.value; if (on < 0.02) return; const wide = Math.floor(t / 8) % 2 === 0
    for (let i = 0; i < A.length; i += 4) {
      const k = B[i], id = B[i + 1], park = B[i + 2] > 0.5, yaw = A[i + 3] + (wide ? k * (Math.sin(t * 0.4 + id) * 0.09 + 0.12) : k * 0.05 + Math.sin(t * 0.28 + id * 0.9) * 0.6), pitch = (wide ? Math.sin(t * 0.28 + id * 0.9) * 0.10 : k * 0.03) + (park ? 0.42 : 0.05), c = Math.cos(pitch), h = id % 3 < 0.5 ? GREEN : id % 3 < 1.5 ? uA.value : uB.value
      glow.ray(A[i], A[i + 1], A[i + 2], Math.sin(yaw) * c, Math.sin(pitch), -Math.cos(yaw) * c, park ? 700 : 1900, h.x * on, h.y * on, h.z * on)
    }
  }
}
const GREEN = new THREE.Vector3(0.10, 1, 0.22)

/** The fourteenth of July: shells over the Eiffel Tower. Which ones are in the air is decided here, fourteen at a time; the flight of their stars is worked out on the GPU. */
const SHELLS = 14, STARS = 170
function fireworks() {
  const at = Array.from({ length: SHELLS }, () => new THREE.Vector4(0, -999, 0, -99)), look = Array.from({ length: SHELLS }, () => new THREE.Vector4(1, 1, 1, 0)), size = Array.from({ length: SHELLS }, () => new THREE.Vector4(80, 3, 0, 0))
  const uAt = T.uniformArray(at, 'vec4'), uLook = T.uniformArray(look, 'vec4'), uSize = T.uniformArray(size, 'vec4'), A: number[] = [], B: number[] = []
  for (let s = 0; s < SHELLS; s++) for (let i = 0; i < STARS; i++) { const y = 1 - 2 * (i + 0.5) / STARS, r = Math.sqrt(1 - y * y), a = i * 2.399963; A.push(Math.cos(a) * r, y, Math.sin(a) * r, s); B.push(Math.random(), Math.random(), i, 0) }
  const m = additive(), vQ = varying(vec3(0)), vI = varying(vec3(0)), vZ = varying(float(0))
  m.vertexNode = Fn(() => {
    const a = attribute('iA', 'vec4'), b = attribute('iB', 'vec4'), p = attribute('position', 'vec3'), S = uAt.element(T.int(a.w)).toVar(), C = uLook.element(T.int(a.w)).toVar(), Z = uSize.element(T.int(a.w)).toVar(), kind = C.w
    // 0 peony, 1 golden willow, 2 ring, 3 comets thrown up in a fan
    const age = uTime.sub(S.w).toVar(), life = Z.y.mul(b.x.mul(0.35).add(0.75)), puff = b.z.lessThan(0.5), fan = kind.greaterThan(2.5), ring = kind.greaterThan(1.5).and(kind.lessThan(2.5)), willow = kind.greaterThan(0.5).and(kind.lessThan(1.5))
    const tilt = Z.z, rim = vec3(a.x, 0, a.z).normalize(), dir = select(fan, normalize(vec3(cos(tilt).mul(b.x.sub(0.5)).mul(3.6), 1, sin(tilt).mul(b.x.sub(0.5)).mul(3.6))), select(ring, vec3(rim.x, rim.x.mul(sin(tilt)).add(rim.z.mul(0.2)), rim.z), a.xyz)), v = Z.x.mul(select(ring, 1, b.y.mul(0.22).add(0.86))), drag = select(willow, 1.1, select(fan, 0.55, 1.9)), g = select(willow, 5.2, select(fan, 7, 4.2))
    const pos = (t: any) => S.xyz.add(dir.mul(v.mul(float(1).sub(exp(t.mul(drag).negate()))))).sub(vec3(0.42, 0, 0.9).mul(t.mul(-1.2))).sub(vec3(0, 1, 0).mul(g.mul(t.mul(t)).mul(0.5).div(t.mul(0.35).add(1))))
    const tail = select(willow, 1.1, select(fan, 0.55, 0.34)), h = pos(max(age, 0)).toVar(), e = pos(max(age.sub(tail), 0)).toVar(), c = mix(e, h, p.y).toVar(), to = cameraPosition.sub(c), far = length(to), side = normalize(cross(h.sub(e).add(vec3(0.001, 0.002, 0)), to)), w = max(far.mul(0.0019), 0.26)
    const rt = normalize(vec3(to.z, 0, to.x.negate())), upv = cross(normalize(to), rt), W = select(puff, S.xyz.add(rt.mul(p.x).add(upv.mul(p.y.mul(2).sub(1))).mul(Z.x.mul(select(fan, 0.4, 1)))), c.add(side.mul(p.x).mul(w))).toVar(), clip = T.cameraProjectionMatrix.mul(T.cameraViewMatrix).mul(vec4(W, 1)).toVar()
    const u = clamp(age.div(life), 0, 1), fade = pow(float(1).sub(u), select(willow, 0.8, 1.3)), twinkle = mix(1, fract(sin(T.floor(uTime.mul(18)).add(b.y.mul(91))).mul(43758.5)).mul(1.6).add(0.2), smoothstep(0.45, 0.8, u)), flash = exp(age.mul(-7))
    const hue = mix(vec3(1, 0.93, 0.8), C.rgb, smoothstep(0.0, 0.05, u)), glowing = C.rgb.mul(exp(age.mul(-1.7)).mul(0.10)).add(vec3(1, 0.9, 0.75).mul(flash.mul(0.35)))
    vQ.assign(vec3(p.xy, select(puff, 1, 0))); vZ.assign(clip.w); vI.assign(select(puff, glowing, hue.mul(fade.mul(twinkle)).mul(4.6).mul(smoothstep(0, 0.7, age).mul(0.82).add(0.18)).mul(min(float(0.22).div(w).add(0.45), 1))).mul(exp(far.mul(-0.00025))))
    return select(age.lessThan(0).or(age.greaterThan(life)), vec4(2, 2, 0.5, 1), clip)
  })()
  m.colorNode = Fn(() => {
    const x = vQ.x, soft = clamp(sceneZ().sub(vZ).add(2).div(4), 0, 1), r = length(vec2(x, vQ.y.mul(2).sub(1)))
    return vec4(vI.mul(select(vQ.z.greaterThan(0.5), exp(r.mul(r).mul(-4)).mul(smoothstep(1, 0.6, r)), exp(x.mul(x).mul(-4)).mul(smoothstep(1, 0.7, abs(x))).mul(pow(vQ.y, 1.2)))).mul(soft), 1)
  })()
  add(quads(A, B), m)
  const HUES = [[0.12, 0.28, 1], [1, 0.95, 0.88], [1, 0.07, 0.06], [1, 0.62, 0.20], [0.20, 1, 0.35], [0.75, 0.22, 1]], R = Math.random; let next = 0, slot = 0
  const fire = (t: number, x: number, y: number, z: number, hue: number, kind: number, r: number, life: number) => { at[slot].set(x, y, z, t); const c = HUES[hue]; look[slot].set(c[0], c[1], c[2], kind); size[slot].set(r, life, R() * 3.14, 0); slot = (slot + 1) % SHELLS }
  return (t: number, light: THREE.Vector3) => {
    if (t >= next) {
      // one at a time, with room to look at each, and a pause after every act
      const act = Math.floor(t / 16) % 4, u = t % 16, a = R() * 6.283, d = 60 + R() * 130, x = Math.cos(a) * d, z = 12 + Math.sin(a) * d
      if (u > 11) next = t + 16 - u
      else if (act === 0) { fire(t, x, 240 + R() * 150, z, Math.floor(R() * 6), R() < 0.25 ? 2 : 0, 70 + R() * 45, 3); next = t + 1.3 + R() * 1.1 }
      else if (act === 1) { for (const [k, y, o] of [[0, 62, 32], [1, 120, 17]]) for (const s of [-1, 1]) fire(t + k * 0.25, s * o, y, 12 + s * o, [3, 1][k], 3, 105 - k * 15, 2.6); next = t + 3.2 }      // comets from the platforms of the tower
      else if (act === 2) { fire(t, x, 320 + R() * 100, z, 3, 1, 100 + R() * 35, 5); next = t + 2.4 + R() * 0.8 }
      else { [0, 1, 2].forEach((h, i) => fire(t + i * 0.25, 150 * (i - 1), 290 + R() * 40, 12 - 150 * (i - 1), h, 0, 85, 3)); next = t + 4.2 }      // blue, white, red, side by side
    }
    light.set(0, 0, 0); for (let i = 0; i < SHELLS; i++) { const u = t - at[i].w; if (u >= 0 && u < 6) light.addScaledVector(HUE.set(look[i].x, look[i].y, look[i].z), Math.exp(-u * 1.5) * (look[i].w === 3 ? 0.15 : 0.4)); if (u >= 0 && u < 3) { const k = 42000 * Math.exp(-u * 1.3); glow.add(at[i].x, at[i].y, at[i].z, look[i].x * k, look[i].y * k, look[i].z * k, 40) } }
  }
}
const HUE = new THREE.Vector3()

/** The Eiffel Tower's own glitter: flash bulbs all over the ironwork, as at the top of every hour, here for twenty seconds of each minute. */
function glitter(tower: THREE.BufferGeometry, x: number, y: number, z: number, yaw: number) {
  const p = tower.attributes.position, n = 2600, A: number[] = [], B: number[] = [], c = Math.cos(yaw), s = Math.sin(yaw), area: number[] = []; let sum = 0; const I = tower.index!.array, v = [0, 1, 2].map(() => new THREE.Vector3()), e = new THREE.Vector3()
  for (let i = 0; i < I.length; i += 3) { v.forEach((q, k) => q.fromBufferAttribute(p, I[i + k])); area.push(sum += e.copy(v[1]).sub(v[0]).cross(v[2].clone().sub(v[0])).length()) }
  for (let i = 0; i < n; i++) { let a = 0, b = area.length - 1; const w = Math.random() * sum; while (a < b) { const m = (a + b) >> 1; if (area[m] < w) a = m + 1; else b = m } v[0].fromBufferAttribute(p, I[a * 3]).lerp(v[1].fromBufferAttribute(p, I[a * 3 + 1]), Math.random()); if (v[0].y < 6) continue; A.push(v[0].x * c + v[0].z * s + x, v[0].y + y, v[0].z * c - v[0].x * s + z, Math.random()); B.push(0, 0, 0, 0) }
  const m = additive(), vQ = varying(vec2(0)), vI = varying(float(0)), vZ = varying(float(0))
  m.vertexNode = Fn(() => {
    const a = attribute('iA', 'vec4'), q = attribute('position', 'vec3'), to = cameraPosition.sub(a.xyz), far = length(to), on = smoothstep(0, 0.01, fract(uTime.div(60).add(0.92))).mul(smoothstep(0.36, 0.34, fract(uTime.div(60).add(0.92)))), beat = uTime.mul(a.w.mul(1.2).add(1.4)).add(a.w.mul(97)), lit = smoothstep(0.88, 0.90, fract(beat)).mul(on)
    const rt = normalize(vec3(to.z, 0, to.x.negate())), upv = cross(normalize(to), rt), sz = max(far.mul(0.0042), 0.7), W = a.xyz.add(rt.mul(q.x).add(upv.mul(q.y.mul(2).sub(1))).mul(sz)), clip = T.cameraProjectionMatrix.mul(T.cameraViewMatrix).mul(vec4(W, 1)).toVar()
    vQ.assign(vec2(q.x, q.y.mul(2).sub(1))); vZ.assign(clip.w); vI.assign(exp(far.mul(-0.0004)).mul(9)); return select(lit.lessThan(0.5), vec4(2, 2, 0.5, 1), clip)
  })()
  m.colorNode = Fn(() => { const r = length(vQ), star = exp(abs(vQ.x).mul(-14)).mul(exp(abs(vQ.y).mul(-3))).add(exp(abs(vQ.y).mul(-14)).mul(exp(abs(vQ.x).mul(-3)))); return vec4(vec3(1, 0.95, 0.86).mul(exp(r.mul(r).mul(-22)).add(star.mul(0.22))).mul(smoothstep(1, 0.7, r)).mul(vI).mul(clamp(sceneZ().sub(vZ).add(2.5).div(1.5), 0, 1)), 1) })()
  add(quads(A, B), m)
}

/** Sets up whatever is on tonight. */
export function makeShow(scene: THREE.Scene, city: City, models: Models) {
  const e = EVENT; if (!WX.lamps || !e) return { update(_t: number) {} }
  let shafts: ((t: number) => void) | null = null, beams: ((t: number) => void) | null = null
  if (e.kind === 'stage') { shafts = heads(); screen(scene, 0, 3.6, 10.2, 12.8, 5, u => aurora(u)); for (const x of [-12.3, 12.3]) screen(scene, x, 4.2, 2.58, 4.8, 3.2, u => aurora(u.mul(vec2(0.45, 1)).add(vec2(x > 0 ? 0.55 : 0, 0)))) }
  if (e.kind === 'film') screen(scene, 0, 2.4, -0.02, 12.4, 7, u => film(u))
  if (LAKE) { fountains(city); beams = lasers() }
  const tower = LANDMARKS.find(l => l.model === 'eiffel'), shells = tower ? fireworks() : null; if (tower) glitter(models.eiffel, tower.at[0], tower.at[1], tower.at[2], tower.yaw)
  const tmp = new THREE.Vector3()
  return {
    update(t: number) {
      shells?.(t, uFlash.value); uLaser.value = lasersOn(t); beams?.(t); shafts?.(t)
      const p = glow.at; if (LAKE && p.y < 830) { const dx = p.x - BURJ[0], dz = p.z - BURJ[1], r = Math.hypot(dx, dz), k = 9000 * Math.max(0, 1 - r / 260), y = Math.max(20, p.y - 25); if (k > 0) for (const [h, o] of [[uA.value, -30], [uB.value, 35]] as const) glow.add(BURJ[0], y + o, BURJ[1], h.x * k, h.y * k, h.z * k, 34) }      // the lit tower is a lamp 800 m tall
      if (e.kind === 'stage') for (const [h, x] of [[uA.value, -9], [uB.value, 9]] as const) glow.add(e.at.x + Math.cos(e.yaw) * x + front.x * 2, e.at.y + 7, e.at.z - Math.sin(e.yaw) * x + front.z * 2, h.x * 330, h.y * 330, h.z * 330, 8)
      if (e.kind !== 'stage' && Math.hypot(p.x - e.at.x, p.y - e.at.y, p.z - e.at.z) < 90) { const s = uShow.value; glow.add(e.at.x, e.at.y + 5, e.at.z, s.x * 130, s.y * 130, s.z * 130, 5) }
      if (e.kind === 'stage') {      // eight seconds a look, half a second to change, and a pulse on every other beat
        const k = t / 8, i = Math.floor(k), f = Math.min(1, (k - i) * 16), a = LOOKS[i % 4], b = LOOKS[(i + 3) % 4], pulse = 0.78 + 0.22 * Math.pow(0.5 + 0.5 * Math.cos(t * Math.PI * 2), 3)
        uA.value.lerpVectors(b[0], a[0], f); uB.value.lerpVectors(b[1], a[1], f); uShow.value.lerpVectors(uA.value, uB.value, 0.35 + 0.25 * Math.sin(t * 0.7)).addScalar(0.16).multiplyScalar(pulse); uBand.value.copy(uB.value).multiplyScalar(0.5).add(tmp.set(0.75, 0.55, 0.38))
      } else if (e.kind === 'film') { const s = Math.floor(t / 9) % 3; uShow.value.set(0.95, 0.68, 0.50).multiplyScalar([1, 1.2, 0.72][s] * (0.94 + 0.06 * Math.sin(t * 5.3) * Math.sin(t * 2.1))) }
      else uShow.value.set(1, 0.55, 0.25)
    },
  }
}
