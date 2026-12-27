import * as THREE from 'three/webgpu'
import { T } from './tsl'
import { motes } from './particles'
const { Fn, vec2, vec3, vec4, float, attribute, varying, cameraPosition, normalize, cross, max, exp, select, smoothstep, length, clamp } = T

/** Lamps that move or flash: a halo around each, and pools of their light on the road. Three sets of buffers in turn, see Stream. */
export class Flares {
  n = 0; k = 0; ring: { A: Float32Array, B: Float32Array, geo: THREE.InstancedBufferGeometry, mesh: THREE.Mesh }[]
  constructor(public cap: number) {
    const m = new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false, depthTest: false, blending: THREE.AdditiveBlending, fog: false, side: THREE.DoubleSide }), vQ = varying(vec3(0)), vI = varying(vec3(0)), vZ = varying(float(0))
    m.vertexNode = Fn(() => {
      const a = attribute('iA', 'vec4'), b = attribute('iB', 'vec4'), q = attribute('position', 'vec3'), pool = b.w.greaterThan(0.5), to = cameraPosition.sub(a.xyz), far = length(to).toVar(), rt = normalize(cross(vec3(0, 1, 0), to)), up = cross(to.div(far), rt)
      const W = a.xyz.add(select(pool, vec3(q.x, 0, q.y).mul(a.w), rt.mul(q.x).add(up.mul(q.y)).mul(max(a.w, far.mul(0.012))))), clip = T.cameraProjectionMatrix.mul(T.cameraViewMatrix).mul(vec4(W, 1)).toVar()
      vQ.assign(vec3(q.xy, b.w)); vZ.assign(clip.w); vI.assign(b.xyz.mul(exp(far.mul(-0.0008)))); return clip
    })()
    m.colorNode = Fn(() => {
      const scene = float(0.05).div(max(motes.depth.sample(T.screenUV).x, 1e-7)), pool = vQ.z.greaterThan(0.5), r = length(vQ.xy), soft = select(pool, clamp(scene.sub(vZ).add(vZ.mul(0.012)).div(0.05), 0, 1), clamp(scene.sub(vZ).add(0.9).div(0.7), 0, 1)), f = float(1).div(r.mul(r).mul(9).add(1))
      return vec4(vI.mul(select(pool, f.mul(f), exp(r.mul(r).mul(-70)).mul(2.4).add(exp(r.mul(-5.5)).mul(0.20)))).mul(smoothstep(1, 0.6, r)).mul(soft), 1)
    })()
    this.ring = [0, 1, 2].map(() => {
      const geo = new THREE.InstancedBufferGeometry(), mk = (name: string) => { const a = new Float32Array(cap * 4); geo.setAttribute(name, new THREE.InstancedBufferAttribute(a, 4)); return a }
      geo.setAttribute('position', new THREE.Float32BufferAttribute([-1, -1, 0, 1, -1, 0, 1, 1, 0, -1, 1, 0], 3)); geo.setIndex([0, 1, 2, 0, 2, 3]); geo.instanceCount = 0; const mesh = new THREE.Mesh(geo, m); mesh.frustumCulled = mesh.visible = false; motes.scene.add(mesh); return { A: mk('iA'), B: mk('iB'), geo, mesh }
    })
  }
  reset() { this.ring[this.k].mesh.visible = false; this.k = (this.k + 1) % 3; this.n = 0 }
  push(x: number, y: number, z: number, size: number, r: number, g: number, b: number, pool = 0) { if (this.n >= this.cap || r + g + b < 0.02) return; const { A, B } = this.ring[this.k], o = this.n++ * 4; A[o] = x; A[o + 1] = y; A[o + 2] = z; A[o + 3] = size; B[o] = r; B[o + 1] = g; B[o + 2] = b; B[o + 3] = pool }
  commit() { const { geo, mesh } = this.ring[this.k]; geo.instanceCount = this.n; mesh.visible = this.n > 0; geo.attributes.iA.needsUpdate = geo.attributes.iB.needsUpdate = true }
}
