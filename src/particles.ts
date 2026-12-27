import * as THREE from 'three/webgpu'
import { T } from './tsl'
import { sunColor, sunDir, uTime, uCamVel, uCam } from './env'
import { windAt } from './wind'
import { heightAt, irradiance, giSample, giEval } from './gi'
import { citySun1, citySunC, carSun } from './shadows'
import { leafTex } from './textures'
import { vnoise, hash33 } from './noise'
import type { City } from './world'
import { CITY } from './city'
import { WX } from './weather'
const LEAVES = WX.trees === 'autumn' && CITY.leaves > 0, SNOW = WX.snow
const { Fn, vec2, vec3, vec4, float, instanceIndex, instancedArray, uniform, attribute, varying, If, fract, floor, sin, cos, mix, max, min, abs, clamp, smoothstep, normalize, cross, dot, texture, positionPrevious, select, length, cameraPosition, exp, pow, positionWorld, dFdx, dFdy } = T

const NL = 7000, ND = 26000, uDt = uniform(1 / 60), uAt = uniform(new THREE.Vector3())
/** Leaves and airborne dust, both simply carried by the solved air. They live in a box that wraps around the plane. */
/** Motes live in their own scene, drawn after temporal upscaling: they cross many pixels per frame and would be averaged away. `depth` is the main pass's, for occlusion. */
export const motes = { scene: new THREE.Scene(), depth: null as any, /** the part of the picture covered by the plane's own layer: corner and size, as fractions */ window: uniform(new THREE.Vector4(0, 0, 1, 1)) }
export function makeParticles(scene: THREE.Scene, renderer: THREE.WebGPURenderer) {
  const lp = instancedArray(NL, 'vec4'), lv = instancedArray(NL, 'vec4'), dp = instancedArray(ND, 'vec4')
  const rnd = (s: number) => hash33(vec3(float(instanceIndex).mul(0.137), float(instanceIndex).mul(0.071).add(s), uTime.mul(0.37).fract().mul(91).add(s)))
  const BL = vec3(70, 46, 70), BD = SNOW ? vec3(34, 20, 34) : vec3(26, 15, 26)
  const init = Fn(() => { lp.element(instanceIndex).assign(vec4(rnd(1).sub(0.5).mul(BL).add(uAt), rnd(2).x)); lv.element(instanceIndex).assign(vec4(0)) })().compute(NL)
  const initD = Fn(() => { dp.element(instanceIndex).assign(vec4(rnd(3).sub(0.5).mul(BD).add(uAt), rnd(4).x)) })().compute(ND)
  const stepL = Fn(() => {
    const P = lp.element(instanceIndex), V = lv.element(instanceIndex), p = P.xyz.toVar(), v = V.xyz.toVar(), id = P.w, ph = id.mul(97), w = windAt(p).xyz.toVar()
    const fall = id.mul(0.7).add(0.75), swing = vec3(sin(uTime.mul(id.mul(2.2).add(2.4)).add(ph)), 0, cos(uTime.mul(id.mul(1.9).add(2.1)).add(ph.mul(1.7)))).mul(0.95)
    const ground = max(heightAt(p), 0.03).toVar(), low = p.y.sub(ground).lessThan(0.10), sp = length(w)
    const want = w.add(swing.mul(smoothstep(0.05, 0.6, p.y.sub(ground)))).sub(vec3(0, fall, 0))
    v.addAssign(want.sub(v).mul(min(uDt.mul(4.5), 1)))
    If(low, () => { v.y.assign(max(v.y, 0)); const lift = smoothstep(1.1, 3.4, sp); v.assign(mix(v.mul(0.8), v.add(vec3(0, sp.mul(0.30).mul(sin(uTime.mul(3).add(ph)).max(0)), 0)), lift)) })
    p.addAssign(v.mul(uDt)); p.y.assign(max(p.y, max(heightAt(p), 0).add(0.035)))
    const d = p.sub(uAt).div(BL).add(0.5), wrapped = fract(d).sub(0.5).mul(BL).add(uAt).toVar(), out = max(max(abs(d.x.sub(0.5)), abs(d.y.sub(0.5))), abs(d.z.sub(0.5))).greaterThan(0.5)
    P.assign(vec4(select(out, wrapped, p), id)); V.assign(vec4(v, V.w.add(uDt.mul(length(v).mul(1.3).add(select(low, 0, 1.3))))))
  })().compute(NL)
  const stepD = Fn(() => { const P = dp.element(instanceIndex), p = P.xyz.toVar(), w = windAt(p).xyz; p.addAssign((SNOW ? w.add(vec3(sin(uTime.mul(1.7).add(P.w.mul(97))).mul(0.35), P.w.mul(-0.7).sub(0.8), cos(uTime.mul(1.3).add(P.w.mul(61))).mul(0.35))) : w).mul(uDt)); P.assign(vec4(fract(p.sub(uAt).div(BD).add(0.5)).sub(0.5).mul(BD).add(uAt), P.w)) })().compute(ND)

  // leaves: curled quads, tumbling
  const lg = new THREE.InstancedBufferGeometry(); lg.setAttribute('position', new THREE.Float32BufferAttribute([-1, -1, 0, 0, -1, 0, 1, -1, 0, -1, 1, 0, 0, 1, 0, 1, 1, 0], 3)); lg.setIndex([0, 1, 4, 0, 4, 3, 1, 2, 5, 1, 5, 4]); lg.instanceCount = NL
  const lm = new THREE.MeshBasicNodeMaterial({ side: THREE.DoubleSide, fog: false }); const vN = varying(vec3(0, 1, 0)), vS = varying(float(0)), vU = varying(vec2(0))
  lm.positionNode = Fn(() => {
    const P = lp.element(instanceIndex), V = lv.element(instanceIndex), q = attribute('position', 'vec3'), a = V.w.mul(P.w.mul(3).add(2)).add(P.w.mul(60)), b = V.w.mul(1.7).add(P.w.mul(31)), fly = smoothstep(0.04, 0.25, P.y.sub(max(heightAt(P.xyz), 0)))
    const ax = normalize(vec3(cos(b), sin(a.mul(0.6)).mul(fly).mul(0.8), sin(b))), by = normalize(cross(ax, normalize(vec3(sin(a).mul(fly).mul(0.9), 1, cos(a).mul(fly).mul(0.9))))), n = cross(ax, by), s = P.w.mul(0.022).add(0.034)
    const kept = step01(P), l = ax.mul(q.x.mul(0.8)).add(by.mul(q.y)).add(n.mul(abs(q.x).mul(0.35).add(q.y.mul(q.y).mul(0.2)))).mul(s).mul(kept), w = P.xyz.add(l)
    vN.assign(n); vS.assign(P.w); vU.assign(vec2(q.x.mul(0.5).add(0.5).add(floor(P.w.mul(3.999))).div(4), q.y.mul(0.5).add(0.5))); positionPrevious.assign(w.sub(V.xyz.mul(uDt))); return w      // where it was a frame ago: without this the upscaler smears its outline over the street
  })()
  lm.maskNode = Fn(() => texture(leafTex, vU).y.greaterThan(0.4))()
  lm.colorNode = Fn(() => {
    const P = positionWorld, n0 = normalize(vN), V = normalize(cameraPosition.sub(P)), n = n0.mul(select(dot(n0, V).lessThan(0), -1, 1)), k = fract(vS.mul(13.7)), l = texture(leafTex, vU).x
    const c = mix(mix(vec3(0.42, 0.30, 0.03), vec3(0.50, 0.17, 0.015), smoothstep(0.2, 0.6, k)), vec3(0.24, 0.08, 0.025), smoothstep(0.6, 1, k)).mul(l.mul(1.6)), sun = sunColor.mul(citySun1(P)).mul(carSun(P)).div(3.14159), nl = dot(n, sunDir)
    const s = giSample(P.add(vec3(0, 1, 0)))      // thin enough to glow with the light from behind
    return c.mul(sun.mul(max(nl, 0).add(max(nl.negate(), 0).mul(0.9))).add(giEval(s, n, 0.667)).add(giEval(s, n.negate(), 0.667).mul(0.7)))
  })()
  const leaves = new THREE.Mesh(lg, lm); leaves.frustumCulled = false; leaves.renderOrder = 1; leaves.name = 'leaves'; leaves.visible = LEAVES; scene.add(leaves)

  // dust: sub-pixel motes that only show where low sun rakes through the air
  const dg = new THREE.InstancedBufferGeometry(); dg.setAttribute('position', new THREE.Float32BufferAttribute([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0], 3)); dg.setIndex([0, 1, 2, 0, 2, 3]); dg.instanceCount = ND
  const dm = new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false, depthTest: false, blending: THREE.AdditiveBlending, fog: false }), vA = varying(float(0)), vQ = varying(vec2(0)), vZ = varying(float(0))
  dm.vertexNode = Fn(() => {
    const P = dp.element(instanceIndex), q = attribute('position', 'vec3').xy, clip = T.cameraProjectionMatrix.mul(T.cameraViewMatrix).mul(vec4(P.xyz, 1)).toVar(), dist = clip.w, px = vec2(1).div(T.viewportSize)
    // each mote is drawn as the line it sweeps past the moving camera while the shutter is open
    const rel = windAt(P.xyz).xyz.sub(uCamVel), tail = T.cameraProjectionMatrix.mul(T.cameraViewMatrix).mul(vec4(P.xyz.sub(rel.mul(0.022)), 1)).toVar(), ok = tail.w.greaterThan(0.15).and(clip.w.greaterThan(0.15)), s0 = clip.xy.div(clip.w).toVar(), s1 = select(ok, tail.xy.div(max(tail.w, 0.15)), s0).toVar()
    const asp = vec2(T.viewportSize.x.div(T.viewportSize.y), 1), dv = s1.sub(s0).mul(asp), ln = length(dv).toVar(), ax = select(ln.greaterThan(1e-5), dv.div(max(ln, 1e-5)), vec2(1, 0)), ay = vec2(ax.y.negate(), ax.x)
    const size = max(vec2(SNOW ? 0.0075 : 0.0030).div(max(dist, 0.1)).mul(vec2(T.cameraProjectionMatrix.element(0).x, T.cameraProjectionMatrix.element(1).y)), px.mul(0.9)), mu = dot(normalize(P.xyz.sub(cameraPosition)), sunDir)
    const e = abs(P.xyz.sub(uAt)).div(BD.mul(0.5)), fade = smoothstep(1, 0.75, max(max(e.x, e.y), e.z)).mul(smoothstep(0.7, 2.4, dist)).mul(smoothstep(18, 4, dist)).mul(select(ok, 1, 0))
    vA.assign((SNOW ? citySunC(P.xyz).mul(0.5).add(0.5) : citySunC(P.xyz)).mul(fade).mul(max(float(0.75).add(pow(max(mu, 0), 8).mul(0.9)), 0)).mul(P.w.mul(P.w).add(0.15)).mul(smoothstep(170, 25, P.y).mul(0.4).add(0.6))); vQ.assign(q); vZ.assign(clip.z.div(clip.w))
    const w = size.y.mul(1.1), off = ax.mul(q.x.mul(ln.mul(0.5).add(w))).add(ay.mul(q.y.mul(w))).div(asp), mid = s0.add(s1).mul(0.5)
    vA.mulAssign(float(1).div(T.sqrt(ln.div(w).mul(0.16).add(1))))
    return vec4(mid.add(off).mul(clip.w), clip.zw)
  })()
  dm.colorNode = Fn(() => vec4((SNOW ? sunColor.mul(0.10).add(vec3(0.42, 0.50, 0.62)) : sunColor.mul(0.11)).mul(vA).mul(smoothstep(1, 0.2, length(vQ))).mul(select(vZ.greaterThan(motes.depth.sample(T.screenUV).x), 1, 0)), 1))()
  const dust = new THREE.Mesh(dg, dm); dust.frustumCulled = false; motes.scene.add(dust)
  let started = false
  return { leaves, dust, update(at: THREE.Vector3, dt: number) { uAt.value.copy(at); uDt.value = Math.min(dt, 0.05); if (!started) { renderer.compute(init); renderer.compute(initD); started = true } if (LEAVES) renderer.compute(stepL); renderer.compute(stepD) } }
}
// high above the streets only a few leaves are ever aloft
const step01 = (P: any) => smoothstep(0, 0.02, exp(max(P.y, 0).div(-34)).add(0.10).sub(fract(P.w.mul(7.7))))

/** Gulls and pigeons going about their evening. Path, wingbeat and glide are all functions of time, so they cost no CPU, and nothing you do disturbs them. */
export function makeBirds(scene: THREE.Scene) {
  // unit bird: wingspan 2 along x, flying towards -z. `part`: 0 body, 1 wing; `st`: position along the span or body, and across it
  const P: number[] = [], S: number[] = [], I: number[] = [], grid = (nu: number, nv: number, f: (u: number, v: number) => number[]) => { const o = P.length / 3; for (let a = 0; a <= nu; a++) for (let b = 0; b <= nv; b++) { const q = f(a / nu, b / nv); P.push(q[0], q[1], q[2]); S.push(q[3], q[4], q[5]) } for (let a = 0; a < nu; a++) for (let b = 0; b < nv; b++) { const k = o + a * (nv + 1) + b; I.push(k, k + nv + 1, k + 1, k + 1, k + nv + 1, k + nv + 2) } }
  const girth = [[0, 0], [0.06, 0.022], [0.12, 0.075], [0.20, 0.085], [0.27, 0.080], [0.42, 0.135], [0.60, 0.125], [0.80, 0.055], [1, 0.012]], rad = (u: number) => { let k = 0; while (k < girth.length - 2 && girth[k + 1][0] < u) k++; const [a, b] = [girth[k], girth[k + 1]], f = (u - a[0]) / (b[0] - a[0]); return a[1] + (b[1] - a[1]) * f * f * (3 - 2 * f) }
  grid(14, 8, (u, v) => { const a = v * 6.28319, r = rad(u); return [Math.cos(a) * r, Math.sin(a) * r * 0.9 + (u < 0.3 ? 0.02 : 0), -0.52 + u * 0.95, 0, u, v] })
  grid(2, 4, (u, v) => { const x = (v - 0.5) * (0.10 + u * 0.24); return [x, 0.012, 0.32 + u * (0.27 - Math.abs(v - 0.5) * 0.10), 0, 1.2, v] })
  for (const side of [-1, 1]) grid(12, 4, (u, v) => { const x = 0.05 + u * 0.95, lead = -0.21 - 0.13 * Math.sin(Math.min(1, u / 0.45) * 1.5708) + Math.max(0, u - 0.42) ** 1.5 * 0.78, ch = (u < 0.45 ? 0.36 - u * 0.10 : 0.315 * Math.pow(Math.max(0, 1 - (u - 0.45) / 0.56), 0.62)) + 0.006; return [x * side, 0.05 + 0.035 * Math.sin(v * 3.1416) * (1 - u), lead + ch * v, 1, u, v] })
  const g = new THREE.InstancedBufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); g.setAttribute('part', new THREE.Float32BufferAttribute(S, 3)); g.setIndex(I)
  let r = 77; const R = () => (r = r * 16807 % 2147483647) / 2147483647, A: number[] = [], B: number[] = []
  // [x, y, z, birds, gull?]. The pattern repeats every 520 m, so there is always life in the sky wherever the plane goes
  const flocks = [[-95, 296, -45, 9, 1], [-150, 286, -70, 34, 0], [-230, 262, -120, 40, 0], [-20, 276, 90, 11, 1], [-300, 300, 30, 28, 0], [-190, 312, -210, 10, 1], [60, 250, -150, 36, 0], [-330, 240, -260, 9, 1], [120, 306, 60, 30, 0], [-60, 236, 190, 38, 0], [-400, 280, 140, 10, 1]]
  flocks.forEach(([x, y, z, n, gull], f) => { for (let k = 0; k < n; k++) { A.push(x, y, z, f + R() * 0.998); B.push(gull, (gull ? 0.80 : 0.42) * (0.9 + R() * 0.2), R(), gull ? 11 : 4.5) } })
  g.setAttribute('iA', new THREE.InstancedBufferAttribute(new Float32Array(A), 4)); g.setAttribute('iB', new THREE.InstancedBufferAttribute(new Float32Array(B), 4)); g.instanceCount = A.length / 4
  const m = new THREE.MeshBasicNodeMaterial({ side: THREE.DoubleSide, fog: false }), vS = varying(vec4(0)), vR = varying(float(0))
  const path = (a: any, b: any, t: any) => {
    const f = floor(a.w), s = fract(a.w).mul(97), w = f.mul(1.37).sin().mul(0.03).add(mix(0.24, 0.13, b.x)), q = t.mul(w).add(f.mul(2.1)), rr = f.mul(1.9).sin().mul(12).add(mix(40, 52, b.x)), L = vec3(520, 130, 520), home0 = a.xyz.add(T.round(uCam.sub(a.xyz).div(L)).mul(L)), home = vec3(home0.x, max(home0.y, 62), home0.z)
    const c = home.add(vec3(q.cos().mul(rr).add(q.mul(0.31).sin().mul(46)), q.mul(0.7).sin().mul(9), q.sin().mul(rr).add(q.mul(0.23).cos().mul(46))))
    return c.add(vec3(s.sin().add(t.mul(0.31).add(s).sin().mul(0.35)), s.mul(1.7).sin().mul(0.42).add(t.mul(0.43).add(s).sin().mul(0.16)), s.mul(2.3).cos().add(t.mul(0.27).add(s).cos().mul(0.35))).mul(b.w))
  }
  const pose = (t: any) => {
    const a = attribute('iA', 'vec4'), b = attribute('iB', 'vec4'), p = attribute('position', 'vec3'), wing = attribute('part', 'vec3').x, s = fract(a.w).mul(97), c = path(a, b, t).toVar(), v = path(a, b, t.add(0.1)).sub(c).toVar(), f = normalize(v).toVar(), v2 = path(a, b, t.add(0.6)).sub(path(a, b, t.add(0.5)))
    const rt = normalize(cross(f, vec3(0, 1, 0))), bank = clamp(dot(v2.sub(v).mul(10), rt).div(0.5).div(9.81), -0.9, 0.9), u0 = cross(rt, f), rr = normalize(rt.sub(u0.mul(bank))), u = cross(rr, f)
    // gulls mostly hang on stiff wings and row now and then; pigeons beat fast with short glides
    const row = smoothstep(mix(-0.75, 0.35, b.x), mix(-0.45, 0.75, b.x), sin(t.mul(mix(0.9, 0.42, b.x)).add(s))), ph = t.mul(mix(38, 16, b.x)).mul(b.z.mul(0.12).add(0.94)).add(s.mul(3)), t1 = sin(ph).mul(row).mul(mix(0.80, 0.48, b.x)).add(mix(0.20, 0.13, b.x)), t2 = t1.add(sin(ph.sub(1.0)).mul(row).mul(0.55)).sub(mix(0.12, 0.26, b.x))
    const x = abs(p.x), el = float(0.42), in1 = min(x, el), out = max(x.sub(el), 0), wx = in1.mul(cos(t1)).add(out.mul(cos(t2))).mul(T.sign(p.x)), wy = in1.mul(sin(t1)).add(out.mul(sin(t2))), l = vec3(mix(p.x, wx, wing), p.y.add(wy.mul(wing)).sub(sin(ph).mul(row).mul(0.035)), p.z.add(out.mul(row).mul(max(cos(ph), 0)).mul(0.22).mul(wing))).mul(b.y)
    return c.add(rr.mul(l.x)).add(u.mul(l.y)).sub(f.mul(l.z))
  }
  m.positionNode = Fn(() => { vS.assign(vec4(attribute('part', 'vec3'), attribute('iB', 'vec4').x)); vR.assign(attribute('iB', 'vec4').z); positionPrevious.assign(pose(uTime.sub(1 / 60))); return pose(uTime) })()
  m.colorNode = Fn(() => {
    const P = positionWorld, V = normalize(cameraPosition.sub(P)), n = normalize(cross(dFdx(P), dFdy(P))).toVar(); n.mulAssign(select(dot(n, V).lessThan(0), -1, 1))
    const wing = vS.x, u = vS.y, v = vS.z, gull = vS.w
    const gw = mix(vec3(0.44, 0.46, 0.48), vec3(0.03, 0.03, 0.035), smoothstep(0.80, 0.87, u)).add(smoothstep(0.86, 0.93, v).mul(0.25)), gb = mix(vec3(0.68, 0.67, 0.64), vec3(0.62, 0.36, 0.05), smoothstep(0.075, 0.055, u))
    const tone = mix(vec3(0.20, 0.21, 0.235), vec3(0.42, 0.42, 0.43), smoothstep(0.45, 0.9, vR)), bar = smoothstep(0.05, 0.02, abs(v.sub(0.72))).add(smoothstep(0.05, 0.02, abs(v.sub(0.48)))).mul(smoothstep(0.5, 0.4, u)), pw = tone.mul(float(1).sub(bar.mul(0.75))).mul(mix(1, 0.5, smoothstep(0.75, 1, u))), pb = mix(vec3(0.07, 0.10, 0.11), tone, smoothstep(0.22, 0.40, u)).mul(mix(1, 0.35, smoothstep(1.1, 1.2, u)))
    const c = mix(mix(pb, pw, wing), mix(gb, gw, wing), gull), nl = dot(n, sunDir), sun = sunColor.mul(citySun1(P)).div(3.14159)
    return c.mul(sun.mul(max(nl, 0).add(max(nl.negate(), 0).mul(wing).mul(0.45))).add(irradiance(P, n)))      // low sun glows through the flight feathers
  })()
  const mesh = new THREE.Mesh(g, m); mesh.frustumCulled = false; mesh.renderOrder = 1; mesh.name = 'birds'; scene.add(mesh); return mesh
}

/** Steam from street vents and rooftop plant: lit puffs that rise, grow and shear off with the local wind. */
export function makeSteam(scene: THREE.Scene, city: City) {
  const src = city.props.steam, n = src.length / 7, K = 18, g = new THREE.InstancedBufferGeometry(), A = new Float32Array(n * K * 4), B = new Float32Array(n * K * 2)
  for (let i = 0; i < n; i++) for (let k = 0; k < K; k++) { const o = i * K + k; A.set([src[i * 7], src[i * 7 + 1], src[i * 7 + 2], k / K], o * 4); B.set([src[i * 7 + 4], (i * 0.618) % 1], o * 2) }
  g.setAttribute('position', new THREE.Float32BufferAttribute([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0], 3)); g.setIndex([0, 1, 2, 0, 2, 3]); g.setAttribute('iA', new THREE.InstancedBufferAttribute(A, 4)); g.setAttribute('iB', new THREE.InstancedBufferAttribute(B, 2)); g.instanceCount = n * K
  const m = new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false, fog: false }), vC = varying(vec3(0)), vQ = varying(vec4(0)), vL = varying(float(0))
  m.positionNode = Fn(() => {
    const a = attribute('iA', 'vec4'), b = attribute('iB', 'vec2'), q = attribute('position', 'vec3').xy, life = fract(a.w.add(uTime.mul(0.16)).add(b.y)).toVar(), age = life.mul(5.2), seed = a.w.mul(37).add(b.y.mul(91))
    const w = windAt(a.xyz.add(vec3(0, 2.5, 0))).xyz, c = a.xyz.add(vec3(0, float(1.7).mul(age).mul(float(1).sub(life.mul(0.35))), 0)).add(w.mul(age).mul(smoothstep(0, 0.5, life)).mul(0.8)).add(vec3(sin(seed.add(age)), 0, cos(seed.mul(1.3).add(age.mul(0.8)))).mul(life).mul(0.8)).toVar()
    const f = normalize(cameraPosition.sub(c)), r = normalize(cross(vec3(0, 1, 0), f)), u = cross(f, r), s = b.x.mul(life.mul(2.5).add(0.35)), rot = seed.add(age.mul(0.25)), qq = vec2(q.x.mul(cos(rot)).sub(q.y.mul(sin(rot))), q.x.mul(sin(rot)).add(q.y.mul(cos(rot))))
    const d = length(cameraPosition.sub(c)), gi = giSample(c.add(vec3(0, 3, 0))), mu = dot(f.negate(), sunDir), ph = pow(max(mu, 0), 5).mul(1.0).add(0.34)
    vC.assign(sunColor.mul(citySunC(c)).mul(ph).mul(0.30).add(giEval(gi, vec3(0, 1, 0), 0.4).mul(0.85))); vQ.assign(vec4(q, seed, age)); vL.assign(pow(float(1).sub(life), 1.4).mul(smoothstep(0, 0.12, life)).mul(smoothstep(0.8, 3, d)).mul(smoothstep(700, 420, d)))
    const w2 = c.add(r.mul(qq.x).add(u.mul(qq.y)).mul(s).mul(select(d.greaterThan(700), 0, 1))); positionPrevious.assign(w2); return w2
  })()
  m.colorNode = Fn(() => { const q = vQ.xy, d = length(q), n1 = vnoise(q.mul(2.1).add(vQ.z).add(vQ.w.mul(0.3))).mul(0.6).add(vnoise(q.mul(5.3).add(vQ.z.mul(2)).sub(vQ.w.mul(0.4))).mul(0.4)), a = smoothstep(1, 0.1, d.add(n1.mul(0.75)).sub(0.18)).mul(vL).mul(0.34); return vec4(vC, clamp(a, 0, 1)) })()
  const mesh = new THREE.Mesh(g, m); mesh.frustumCulled = false; mesh.renderOrder = 15; scene.add(mesh); return mesh
}
