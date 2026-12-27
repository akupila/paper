import * as THREE from 'three/webgpu'
import { T } from './tsl'
import { uTime } from './env'
import { vnoise } from './noise'
import { motes } from './particles'
import { WX, LAMP } from './weather'
const { Fn, vec2, vec3, vec4, float, attribute, varying, cameraPosition, normalize, max, min, abs, exp, pow, dot, mix, select, smoothstep, length, clamp, sin, cos } = T

/** Headlights at work: beams in the damp air, pools on the road, and every lamp's long reflection in the wet asphalt.
 *  One instanced draw, blended in after upscaling so it leaves the motion vectors of the road alone. */
export class Beams {
  n = 0; k = 0; ring: { A: Float32Array, B: Float32Array, geo: THREE.InstancedBufferGeometry, mesh: THREE.Mesh }[]
  constructor(public cap = 1400) {
    const P: number[] = [], Q: number[] = [], I: number[] = [], SEG = 14, quad = (kind: number, side: number, end: number) => { const o = P.length / 3; for (const [x, y] of [[0, -1], [1, -1], [1, 1], [0, 1]]) { P.push(x, y, 0); Q.push(kind, side, end) } I.push(o, o + 1, o + 2, o, o + 2, o + 3) }
    for (const side of [-1, 1]) for (let k = 0; k < SEG; k++) { const o = P.length / 3; for (const [u, a] of [[0, k], [1, k], [1, k + 1], [0, k + 1]]) { P.push(u, Math.cos(a / SEG * 6.28319), Math.sin(a / SEG * 6.28319)); Q.push(0, side, 1) } I.push(o, o + 1, o + 2, o, o + 2, o + 3) }
    quad(1, 0, 1); for (const e of [1, -1]) for (const s of [-1, 1]) quad(2, s, e)
    const pos = new THREE.Float32BufferAttribute(P, 3), part = new THREE.Float32BufferAttribute(Q, 3), idx = new THREE.Uint16BufferAttribute(I, 1)
    const m = new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false, depthTest: false, blending: THREE.AdditiveBlending, fog: false, side: THREE.DoubleSide })
    const vK = varying(vec3(0)), vL = varying(vec4(0)), vN = varying(vec3(0)), vW = varying(vec3(0)), vZ = varying(float(0)), vI = varying(vec3(0))
    m.vertexNode = Fn(() => {
      const a = attribute('iA', 'vec4'), b = attribute('iB', 'vec4'), p = attribute('position', 'vec3'), q = attribute('part', 'vec3'), c = cos(a.w), s = sin(a.w), rot = (v: any) => vec3(v.x.mul(c).add(v.z.mul(s)), v.y, v.z.mul(c).sub(v.x.mul(s)))
      const front = b.x.mul(0.5).sub(0.05), lz = b.y.mul(0.72), h = b.z, cam = cameraPosition, W = vec3(0).toVar(), N = vec3(0, 1, 0).toVar(), L = vec4(0).toVar(), I0 = vec3(0).toVar()
      const far = length(cam.sub(a.xyz)).toVar(), fade = smoothstep(b.w, b.w.mul(0.6), far).mul(exp(far.mul(-0.0007)))
      T.If(q.x.lessThan(0.5), () => {                                    // beam
        const u = p.x, r = u.mul(1.9).add(0.07); W.assign(rot(vec3(front.add(u.mul(17)), max(h.sub(u.mul(0.50)).add(p.y.mul(u.mul(0.85).add(0.06))), 0.05), q.y.mul(lz).add(p.z.mul(r)))).add(a.xyz)); N.assign(rot(vec3(-0.1, p.y, p.z))); L.assign(vec4(u, 0, 0, 0))
        const fwd = rot(vec3(1, 0, 0)), mu = dot(fwd, normalize(cam.sub(a.xyz))); I0.assign(vec3(1, 0.86, 0.64).mul(fade).mul(pow(max(mu, 0), 3).mul(1.6).add(0.55)))
      }).ElseIf(q.x.lessThan(1.5), () => {                               // pool on the road
        const x = p.x.mul(30), z = p.y.mul(6); W.assign(rot(vec3(front.add(x), 0.05, z)).add(a.xyz)); L.assign(vec4(x, z, lz, 0)); I0.assign(vec3(1, 0.86, 0.64).mul(fade))
      }).Else(() => {                                                    // mirror image of a lamp, drawn out by the roughness of the road
        const lamp = rot(vec3(front.mul(q.z), h, q.y.mul(lz))).add(a.xyz).toVar(), d = cam.xz.sub(lamp.xz).toVar(), D = max(length(d), 0.5).toVar(), dir = d.div(D), H = max(cam.y.sub(a.y), 0.3), mir = D.mul(h).div(h.add(H)), s0 = mir.mul(0.25), s1 = min(mir.mul(3).add(0.4), D.mul(0.85)), along = mix(s0, s1, p.x), wide = D.mul(0.0035).add(0.13)
        W.assign(vec3(lamp.x.add(dir.x.mul(along)).sub(dir.y.mul(p.y).mul(wide)), 0.05, lamp.z.add(dir.y.mul(along)).add(dir.x.mul(p.y).mul(wide)))); W.y.addAssign(a.y); L.assign(vec4(p.x, p.y, 0, 0))
        const graze = H.add(h).div(length(vec2(D, H.add(h)))), F = pow(float(1).sub(graze), 5).mul(0.98).add(0.02), facing = pow(max(dot(rot(vec3(q.z, 0, 0)).xz, dir), 0), 0.7)
        I0.assign(select(q.z.greaterThan(0), vec3(15, 12.5, 9), vec3(3.6, 0.12, 0.05)).mul(F).mul(facing).mul(fade).mul(smoothstep(0.1, 1, cam.y.sub(a.y))))      // seen from below an expressway there is no road surface to reflect in
      })
      const clip = T.cameraProjectionMatrix.mul(T.cameraViewMatrix).mul(vec4(W, 1)).toVar(); vK.assign(q); vL.assign(L); vN.assign(N); vW.assign(W); vI.assign(I0); vZ.assign(clip.w); return clip
    })()
    m.colorNode = Fn(() => {
      const scene = float(0.05).div(max(motes.depth.sample(T.screenUV).x, 1e-7)), soft = clamp(scene.sub(vZ).add(vZ.mul(0.012)).div(select(vK.x.lessThan(0.5), 0.5, 0.05)), 0, 1), k = float(0).toVar(), V = normalize(cameraPosition.sub(vW))
      const mist = vnoise(vW.xz.mul(0.7).add(uTime.mul(vec2(0.5, 0.35)))).mul(0.7).add(0.55)
      T.If(vK.x.lessThan(0.5), () => { const u = vL.x; k.assign(pow(abs(dot(normalize(vN), V)), 1.6).mul(pow(float(1).sub(u), 1.5)).div(u.mul(7).add(0.5)).mul(0.42).mul(mist)) })
        .ElseIf(vK.x.lessThan(1.5), () => { const x = vL.x, w = x.mul(0.10).add(0.38), e = (s: number) => { const q = vL.y.sub(vL.z.mul(s)).div(w); return exp(q.mul(q).negate()) }; k.assign(e(1).add(e(-1)).mul(smoothstep(0.2, 3.5, x)).mul(exp(x.div(-7.5))).mul(smoothstep(30, 22, x)).mul(0.55)) })
        .Else(() => { const u = vL.x, ripple = vnoise(vW.xz.mul(vec2(5, 5))).mul(0.8).add(0.45); k.assign(exp(vL.y.mul(vL.y).mul(-4)).mul(smoothstep(0, 0.22, u)).mul(smoothstep(1, 0.25, u)).mul(ripple)) })
      return vec4(vI.mul(k).mul(soft).mul(vec3(...LAMP)).mul(select(vK.x.greaterThan(1.5), WX.wet ? 1 : WX.snow ? 0.45 : 0, select(vK.x.lessThan(0.5), WX.beams * (0.35 + 0.65 * WX.street), WX.beams * (WX.wet ? 1 : 0.6)))), 1)
    })()
    // three sets of buffers, used in turn: see Stream
    this.ring = [0, 1, 2].map(() => {
      const geo = new THREE.InstancedBufferGeometry(), mk = (name: string) => { const a = new Float32Array(cap * 4); geo.setAttribute(name, new THREE.InstancedBufferAttribute(a, 4)); return a }
      geo.setAttribute('position', pos); geo.setAttribute('part', part); geo.setIndex(idx); geo.instanceCount = 0; const mesh = new THREE.Mesh(geo, m); mesh.frustumCulled = mesh.visible = false; motes.scene.add(mesh); return { A: mk('iA'), B: mk('iB'), geo, mesh }
    })
  }
  reset() { this.ring[this.k].mesh.visible = false; this.k = (this.k + 1) % 3; this.n = 0 }
  /** Pose, vehicle length, half width, lamp height and the distance at which its light has faded out. */
  push(cur: ArrayLike<number>, len: number, hw: number, h: number, reach: number) { if (this.n >= this.cap) return; const { A, B } = this.ring[this.k], o = this.n++ * 4; for (let i = 0; i < 4; i++) A[o + i] = cur[i]; B[o] = len; B[o + 1] = hw; B[o + 2] = h; B[o + 3] = reach }
  commit() { const { geo, mesh } = this.ring[this.k]; geo.instanceCount = this.n; mesh.visible = this.n > 0; for (const k of ['iA', 'iB']) { const a = geo.attributes[k] as THREE.InstancedBufferAttribute; a.clearUpdateRanges(); a.addUpdateRange(0, this.n * 4); a.needsUpdate = true } }
}
