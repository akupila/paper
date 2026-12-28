import * as THREE from 'three/webgpu'
import { T } from './tsl'
import { SUN, MAP, uTime } from './env'
import { ign, vnoise } from './noise'
import { CITY } from './city'
import { WX } from './weather'
import { PHONE } from './touch'
const { Fn, vec2, vec3, vec4, float, uniform, texture, Loop, int, max, min, clamp, sqrt, dot, select, ivec2, step } = T

/** An orthographic sun view. `once` maps are rendered a single time at load. */
export class SunMap {
  cam = new THREE.OrthographicCamera(); scene = new THREE.Scene(); rt: THREE.RenderTarget; mat = uniform(new THREE.Matrix4()); depth: THREE.DepthTexture
  w: number; h: number; ext = new THREE.Vector3()
  constructor(w: number, h: number) {
    this.w = w; this.h = h
    this.depth = new THREE.DepthTexture(w, h, THREE.FloatType); this.depth.compareFunction = THREE.GreaterEqualCompare; this.depth.minFilter = this.depth.magFilter = THREE.LinearFilter
    this.rt = new THREE.RenderTarget(w, h, { depthTexture: this.depth, format: THREE.RedFormat, type: THREE.UnsignedByteType })
    this.scene.matrixWorldAutoUpdate = true
  }
  /** Fits the frustum to world points. Points behind the sun plane are covered by `back`. */
  fit(points: THREE.Vector3[], back = 50) {
    const c = this.cam; c.position.set(0, 0, 0); c.up.set(0, 1, 0); c.lookAt(SUN.clone().negate()); c.updateMatrixWorld()
    const b = new THREE.Box3().setFromPoints(points.map(p => p.clone().applyMatrix4(c.matrixWorldInverse)))
    c.left = b.min.x; c.right = b.max.x; c.bottom = b.min.y; c.top = b.max.y; c.near = -b.max.z - back; c.far = -b.min.z + 5
    this.ext.set(c.right - c.left, c.top - c.bottom, c.far - c.near); this.sync()
  }
  /** Follows a point, snapped to texels. */
  follow(p: THREE.Vector3, half: number, depth: number) {
    const c = this.cam; c.position.set(0, 0, 0); c.lookAt(SUN.clone().negate()); c.updateMatrixWorld(); const q = p.clone().applyMatrix4(c.matrixWorldInverse), t = half * 2 / this.w
    q.x = Math.round(q.x / t) * t; q.y = Math.round(q.y / t) * t
    c.left = q.x - half; c.right = q.x + half; c.bottom = q.y - half; c.top = q.y + half; c.near = -q.z - depth; c.far = -q.z + depth; this.ext.set(half * 2, half * 2, depth * 2); this.sync()
  }
  private sync() { this.cam.updateProjectionMatrix() }
  render(r: THREE.WebGPURenderer) {
    r.setRenderTarget(this.rt); r.clear(); r.render(this.scene, this.cam); r.setRenderTarget(null)
    this.mat.value.multiplyMatrices(this.cam.projectionMatrix, this.cam.matrixWorldInverse)
  }
  /** The same picture, a few meshes at a time: a phone has neither the time nor the memory to sort a whole city into tiles in one go. */
  async renderInParts(r: THREE.WebGPURenderer) {
    const all = [...this.scene.children], clear = r.autoClear, N = 2; for (const o of all) o.visible = false; r.setRenderTarget(this.rt); r.clear(); r.autoClear = false
    for (let i = 0; i < all.length; i += N) { const part = all.slice(i, i + N); for (const o of part) o.visible = true; r.setRenderTarget(this.rt); r.render(this.scene, this.cam); r.setRenderTarget(null); for (const o of part) o.visible = false; await (r.backend as any).device.queue.onSubmittedWorkDone() }
    r.autoClear = clear; for (const o of all) o.visible = true; this.mat.value.multiplyMatrices(this.cam.projectionMatrix, this.cam.matrixWorldInverse)
  }
  coord(p: any) { const c = this.mat.mul(vec4(p, 1)).xyz; return vec3(c.x.mul(0.5).add(0.5), c.y.mul(-0.5).add(0.5), c.z) }
}

export const cityMap = PHONE ? new SunMap(8192, 2048) : new SunMap(16384, 4096)
export const carMap = new SunMap(2048, 2048)
export const planeMap = new SunMap(1024, 1024)

export function fitCity() {
  const h = MAP / 2, pts: THREE.Vector3[] = []
  for (const x of [-h, h]) for (const z of [-h, h]) for (const y of [0, CITY.top + 5]) pts.push(new THREE.Vector3(x, y, z))
  cityMap.fit(pts)
}

const perpH = new THREE.Vector3(0, 1, 0).cross(SUN).normalize(), perpV = SUN.clone().cross(perpH).normalize()
/** Sunlight reaches the city through gaps in the cloud deck. Shared by surfaces and air, so every beam lands on something. */
export const cloudGap = Fn(([p]: any) => {
  const a = dot(p, vec3(perpH.x, perpH.y, perpH.z)), b = dot(p, vec3(perpV.x, perpV.y, perpV.z)), q = vec2(a.div(290).add(uTime.mul(0.006)), b.div(120).add(3.3))
  return T.smoothstep(0.30, 0.62, vnoise(q).mul(0.68).add(vnoise(q.mul(2.7).add(5)).mul(0.32))).mul(1 - WX.gap).add(WX.gap)
})

/** One hardware-filtered tap: used by volumetrics and reflections. */
export const citySun1 = Fn(([p]: any) => { const c = cityMap.coord(p).toVar(); const inside = c.x.greaterThan(0).and(c.x.lessThan(1)).and(c.y.greaterThan(0)).and(c.y.lessThan(1)); return select(inside, texture(cityMap.depth, c.xy).compare(max(c.z, 0).add(0.0002)), 1).mul(cloudGap(p)) })

/** Compute shaders cannot use comparison samplers, so bakes read raw depth. */
export const citySunC = Fn(([p]: any) => { const c = cityMap.coord(p).toVar(); const d = texture(cityMap.depth).load(ivec2(clamp(c.xy, 0, 1).mul(vec2(cityMap.w - 1, cityMap.h - 1)))).x; return select(d.greaterThan(c.z.add(0.0004)), 0, 1) })

/** Percentage-closer soft shadows: penumbra grows with distance to the occluder, as for the real solar disc. */
export const citySun = Fn(([p, n, nl]: any) => {
  const off = p.add(n.mul(float(0.22).add(float(0.5).mul(float(1).sub(nl)))))
  const c = cityMap.coord(off).toVar(), z = max(c.z, 0).add(0.00005).toVar(), r0 = ign().toVar(), res = float(1).toVar()
  T.If(c.x.greaterThan(0).and(c.x.lessThan(1)).and(c.y.greaterThan(0)).and(c.y.lessThan(1)), () => {
    const size = vec2(cityMap.w, cityMap.h), ext = uniform(cityMap.ext), sum = float(0).toVar(), cnt = float(0).toVar()
    const disk = (i: any, k: number) => { const a = float(i).mul(2.399963).add(r0.mul(6.2831853)), r = sqrt(float(i).add(0.5).div(k)); return vec2(a.cos(), a.sin()).mul(r) }
    Loop({ start: int(0), end: int(5), type: 'int', condition: '<' }, ({ i }: any) => {
      const q = c.xy.add(disk(i, 5).mul(2.4).div(ext.xy)), d = texture(cityMap.depth).load(ivec2(q.mul(size))).x, hit = step(z, d)
      sum.addAssign(d.mul(hit)); cnt.addAssign(hit)
    })
    T.If(cnt.greaterThan(0), () => {
      const dist = sum.div(cnt).sub(c.z).mul(ext.z), rad = clamp(dist.mul(0.0075), 0.16, 2.4), a = float(0).toVar()
      Loop({ start: int(0), end: int(6), type: 'int', condition: '<' }, ({ i }: any) => { a.addAssign(texture(cityMap.depth, c.xy.add(disk(i, 6).mul(rad).div(ext.xy))).compare(z)) })
      res.assign(a.div(6))
    })
  })
  return res.mul(cloudGap(p))
})
const mapTap = (m: SunMap, p: any, bias: number, rad: number) => Fn(() => {
  const c = m.coord(p).toVar(), res = float(1).toVar(), r0 = ign()
  T.If(c.x.greaterThan(0.001).and(c.x.lessThan(0.999)).and(c.y.greaterThan(0.001)).and(c.y.lessThan(0.999)).and(c.z.lessThan(1)), () => {
    const a = float(0).toVar()
    Loop({ start: int(0), end: int(4), type: 'int', condition: '<' }, ({ i }: any) => { const t = float(i).mul(2.399963).add(r0.mul(6.2831853)); a.addAssign(texture(m.depth, c.xy.add(vec2(t.cos(), t.sin()).mul(sqrt(float(i).add(0.5).div(4))).mul(rad / m.w))).compare(max(c.z, 0).add(bias))) })
    res.assign(a.div(4))
  })
  return res
})()
export const carSun = (p: any) => mapTap(carMap, p, 0.0006, 2.5)
/** The plane's own shadow on itself, without sampling noise: it is drawn outside the temporal filter. */
export const planeSelf = Fn(([p]: any) => {
  if (WX.night) return float(1)
  const c = planeMap.coord(p).toVar(), a = float(0).toVar()
  for (let i = 0; i < 12; i++) { const t = i * 2.399963, r = Math.sqrt((i + 0.5) / 12) * 4.5 / planeMap.w; a.addAssign(texture(planeMap.depth, c.xy.add(vec2(Math.cos(t) * r, Math.sin(t) * r))).compare(max(c.z, 0).add(0.002))) }
  return a.div(12)
})
export const planeSun = (p: any) => mapTap(planeMap, p, 0.002, 3)
