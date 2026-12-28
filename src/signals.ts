import * as THREE from 'three/webgpu'
import { T } from './tsl'
import { motes } from './particles'
import { chosen } from './city'
import { WX } from './weather'
import { greenOf, cycleOf, YELLOW } from './roads'
import type { City } from './world'
const { Fn, vec2, vec3, vec4, float, attribute, varying, uniform, max, exp, select, smoothstep, length, clamp, abs, dot, cos, sin, step, mod, cameraPosition, normalize, cross } = T

/** The clock the traffic lights go by, in seconds. */
export const uSignal = uniform(0)
/** Where the lamps are on scripts/signals.py's masts: x along the driver's way, y up, z to the right; `flat` ones have their lamps side by side. The arm of New York's is as long as the street needs. */
export const HEADS: Record<string, { at: number[][], gap: number, r: number, flat?: number }> = {
  nyc: { at: [[-0.2, 5.35, -4.1], [-0.2, 3.45, -0.32]], gap: 0.31, r: 0.105 }, tokyo: { at: [[-0.2, 5.3, 3.2]], gap: 0.36, r: 0.14, flat: 1 }, paris: { at: [[-0.17, 2.85, 0]], gap: 0.25, r: 0.095 },
  dubai: { at: [[-0.2, 3.3, 0], [-0.2, 5.6, -3.4]], gap: 0.33, r: 0.12 }, helsinki: { at: [[-0.18, 3.0, 0]], gap: 0.29, r: 0.10 },
}
/** Every lamp of every traffic light, in one draw. Which one is lit follows from the clock, so nothing is uploaded. */
export function makeSignals(scene: THREE.Scene, city: City) {
  const net = city.meta.net, heads: number[][] = net.heads ?? [], H = HEADS[chosen as string]; if (!heads.length || !H) return
  const n = heads.length * H.at.length, A = new Float32Array(n * 4), B = new Float32Array(n * 4), C = new Float32Array(n * 2); let i = 0
  for (const [x, z, yaw, j, ph] of heads) for (const [ax, ay, az] of H.at) { const J = net.juncs[j], g = greenOf(J.share, ph), c = Math.cos(yaw), s = Math.sin(yaw), y = 0.16 + ay; A.set([x + ax * c + az * s, y, z - ax * s + az * c, yaw], i * 4); B.set([g[0], g[1], cycleOf(J.share.length), J.at], i * 4); C.set([ax, az], i * 2); i++ }
  const quad = (glow: boolean) => { const g = new THREE.InstancedBufferGeometry(), p: number[] = [], idx: number[] = []; for (let k = 0; k < 3; k++) { for (const [u, v] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) p.push(u, v, k); const o = k * 4; idx.push(o, o + 1, o + 2, o, o + 2, o + 3) } void glow; g.setAttribute('position', new THREE.Float32BufferAttribute(p, 3)); g.setIndex(idx); g.setAttribute('iA', new THREE.InstancedBufferAttribute(A, 4)); g.setAttribute('iB', new THREE.InstancedBufferAttribute(B, 4)); g.instanceCount = n; return g }
  const lamp = (k: any, a: any) => { const f = vec3(a.w.cos(), 0, a.w.sin().negate()), rt = vec3(a.w.sin(), 0, a.w.cos()), o = k.sub(1); void f; return a.xyz.add(H.flat ? rt.mul(o.mul(-H.gap)) : vec3(0, o.mul(-H.gap), 0)) }      // red on top, or nearest the middle of the road
  const lit = (k: any, b: any) => { const t = mod(uSignal.sub(b.w).add(b.z.mul(64)), b.z), green = step(b.x, t).mul(step(t, b.y)), yellow = step(b.y, t).mul(step(t, b.y.add(YELLOW))); return select(k.lessThan(0.5), float(1).sub(green).sub(yellow), select(k.lessThan(1.5), yellow, green)) }
  const tone = (k: any) => select(k.lessThan(0.5), vec3(1, 0.035, 0.02), select(k.lessThan(1.5), vec3(1, 0.42, 0.02), chosen === 'tokyo' ? vec3(0.03, 0.85, 0.62) : vec3(0.05, 1, 0.42)))
  // the glass of each lamp, facing the traffic
  const m = new THREE.MeshBasicNodeMaterial({ fog: false, side: THREE.DoubleSide }), vQ = varying(vec3(0)), vL = varying(float(0))
  m.positionNode = Fn(() => { const q = attribute('position', 'vec3'), a = attribute('iA', 'vec4'), rt = vec3(sin(a.w), 0, cos(a.w)); vQ.assign(q); vL.assign(lit(q.z, attribute('iB', 'vec4'))); const at = lamp(q.z, a).add(rt.mul(q.x).add(vec3(0, 1, 0).mul(q.y)).mul(H.r)).toVar(); T.positionPrevious.assign(at); return at })()
  m.maskNode = length(vQ.xy).lessThan(1); m.colorNode = Fn(() => { const r = length(vQ.xy); return tone(vQ.z).mul(vL.mul(WX.night ? 7 : 16).mul(float(1.25).sub(r.mul(0.5))).add(0.012)) })()
  const lens = new THREE.Mesh(quad(false), m); lens.frustumCulled = false; lens.renderOrder = 1; lens.name = 'signals'; scene.add(lens)
  // and its shine in the air, seen from the front
  const h = new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false, depthTest: false, blending: THREE.AdditiveBlending, fog: false, side: THREE.DoubleSide }), gQ = varying(vec3(0)), gI = varying(float(0)), gZ = varying(float(0))
  h.vertexNode = Fn(() => {
    const q = attribute('position', 'vec3'), a = attribute('iA', 'vec4'), P = lamp(q.z, a).toVar(), to = cameraPosition.sub(P), far = length(to).toVar(), v = to.div(far), rt = normalize(cross(vec3(0, 1, 0), v)), up = cross(v, rt), face = dot(v, vec3(cos(a.w).negate(), 0, sin(a.w))).max(0)
    const I = lit(q.z, attribute('iB', 'vec4')).mul(face.mul(1.2).min(1)).mul(smoothstep(900, 500, far)).toVar(), W = P.add(rt.mul(q.x).add(up.mul(q.y)).mul(max(float(0.75), far.mul(0.0075)))), clip = T.cameraProjectionMatrix.mul(T.cameraViewMatrix).mul(vec4(W, 1)).toVar()
    gQ.assign(q); gI.assign(I); gZ.assign(clip.w); return select(I.greaterThan(0.01), clip, vec4(0, 0, -1, 0))
  })()
  h.colorNode = Fn(() => { const scn = float(0.05).div(max(motes.depth.sample(T.screenUV).x, 1e-7)), r = length(gQ.xy), soft = clamp(scn.sub(gZ).add(0.6).div(0.5), 0, 1); return vec4(tone(gQ.z).mul(exp(r.mul(r).mul(-60)).mul(1.6).add(exp(r.mul(-5)).mul(0.22))).mul(smoothstep(1, 0.6, r)).mul(gI).mul(soft).mul(WX.night ? 1 : 0.55), 1) })()
  const halo = new THREE.Mesh(quad(true), h); halo.frustumCulled = false; motes.scene.add(halo); void abs; void vec2
}
