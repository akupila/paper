import * as THREE from 'three/webgpu'
import { T } from './tsl'
import { uTime, uBefore, detail3d, foot, uBias } from './env'
import { CITY, WORLD, chosen } from './city'
import { WX, DECK, LANDMARKS, TERRACES, LAMP, DEEP } from './weather'
import { snowAlbedo, snowNormal, snowCover, snowCap } from './snow'
import { foliageTex, detail, LAYER } from './textures'
import { shade, viewDir, schlick } from './shading'
import { reflectCity } from './gi'
import { skyRadiance } from './sky'
import { withMirror } from './mirror'
import { cityMap } from './shadows'
import { ign, vnoise } from './noise'
import type { City } from './world'
import { Pack } from './pack'
import { LAKE, ledWall } from './event'
import { fansOf } from './wash'
const { exp, Fn, vec2, vec3, float, int, attribute, varying, positionPrevious, positionWorld, normalize, cos, sin, mix, select, texture, round, fract, abs, max, min, dot, If, clamp, smoothstep, uniform } = T

/** Which part of a leaf card is solid: a cluster of leaves, or in winter the twigs that carried them. */
const leafMask = (u: any) => {
  if (WX.trees !== 'bare') return texture(foliageTex, u).bias(uBias).y.greaterThan(0.42)
  const q = fract(u.mul(2)), x = abs(q.x.sub(0.5).add(q.y.mul(7).sin().mul(0.035))), w = foot(q.y).mul(0.45).clamp(0, 0.05), side = abs(fract(q.y.sub(x.mul(1.1)).mul(4.5)).sub(0.5)).div(4.5)
  return x.lessThan(w.add(0.011)).or(side.lessThan(w.add(0.007)).and(x.lessThan(q.y.oneMinus().mul(0.42).add(0.05))))
}

export type Models = Record<string, THREE.BufferGeometry>
/** Lamps mounted on landmark models: flat x, y, z lists in model space. */
export const landmarkLights: Record<string, number[]> = {}
export const uWind = uniform(new THREE.Vector3(1, 0, 1))
const [MATTE, PAINT, GLASS, HEAD, TAIL, METAL, LEAF, CLOTH, SIGN, FLOOD, CARVED] = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10]
type Moving = boolean | 'walk' | 'ride' | 'sway' | 'spin'
/** The people of a summer evening: 1.6 MB of their own, fetched when they are out. */
const EVENING = WX.night && TERRACES

export async function loadModels(): Promise<Models> {
  const out: Models = {}, packs = await Promise.all(['world', WORLD, ...(EVENING ? ['world/crowd'] : [])].map(d => Pack.open<{ names: string[], lights?: Record<string, number[]> }>(`${d}/models.pak`)))      // shared props, then what only this city has
  for (const p of packs) {
    Object.assign(landmarkLights, p.meta.lights)
    for (const k of p.meta.names) {
      const g = new THREE.BufferGeometry(), a = (s: string, n: number) => new THREE.BufferAttribute(p.floats(`${k}.${s}`), n)
      g.setAttribute('position', a('pos', 3)); g.setAttribute('nrm3', a('nor', 3)); g.setAttribute('tint', a('col', 3)); g.setAttribute('mat2', a('mat', 2)); g.setAttribute('uv', a('uv', 2)); g.setIndex(new THREE.BufferAttribute(p.index(`${k}.idx`), 1)); out[k] = g
    }
  }
  if (DEEP) for (const [k, d] of [['sedan', 0.15], ['suv', 0.16], ['sedanlo', 0.15], ['suvlo', 0.16], ['shelter', 0.17]] as const) out[`${k}snow`] = snowCap(out[k], d)
  return out
}

/** Instances are (position, yaw) + (scale, seed); moving ones also carry last frame's pose for motion vectors. */
const spin = (v: any, a: any) => { const c = cos(a), s = sin(a); return vec3(v.x.mul(c).add(v.z.mul(s)), v.y, v.z.mul(c).sub(v.x.mul(s))) }
function placement(moving: Moving, foliage: boolean) {
  return Fn(() => {
    const A = attribute('iA', 'vec4'), B = attribute('iB', 'vec4'), g = attribute('position', 'vec3'), b = g.toVar()
    if (moving === 'walk') {      // legs swing from the hip and arms from the shoulder; the fraction of the material code says which and how
      const m = attribute('mat2', 'vec2').x, w = m.sub(round(m)), leg = abs(w).greaterThan(0.25), a = sin(B.w).mul(T.sign(w)).mul(select(abs(w).lessThan(0.05), 0, select(leg, 0.46, 0.34))), pivot = select(leg, 0.92, 1.41), d = pivot.sub(g.y)
      b.assign(vec3(g.x.mul(cos(a)).add(d.mul(sin(a))), pivot.sub(d.mul(cos(a))).add(g.x.mul(sin(a))).add(abs(cos(B.w)).mul(0.025)), g.z))
    }
    if (moving === 'ride') {      // the foot goes round with the pedal, and the knee is where thigh and shin meet; the seed is the angle of the crank
      const m = attribute('mat2', 'vec2').x, w = m.sub(round(m)), a = B.w.add(select(w.greaterThan(0), 0, Math.PI)), H = vec2(-0.20, 0.98), U = 0.43, D = 0.42, foot = vec2(cos(a), sin(a)).mul(0.17).add(vec2(-0.16, 0.40)).toVar(), to = foot.sub(H).toVar(), d = to.length().toVar()
      const up = T.atan(to.x, to.y.negate()).add(T.acos(clamp(d.mul(d).add(U * U - D * D).div(d.mul(2 * U)), -1, 1))).toVar(), knee = H.add(vec2(sin(up), cos(up).negate()).mul(U)).toVar(), low = T.atan(foot.x.sub(knee.x), knee.y.sub(foot.y))
      const turn = (o: any, e: any, by: any) => { const q = g.xy.sub(o), c = cos(by), s = sin(by); return vec3(e.add(vec2(q.x.mul(c).sub(q.y.mul(s)), q.y.mul(c).add(q.x.mul(s)))), g.z) }
      b.assign(select(abs(w).lessThan(0.05), g, select(abs(w).greaterThan(0.25), turn(H, H, up), turn(H.sub(vec2(0, U)), knee, low))))
    }
    if (moving === 'sway') {      // the model holds the way to a second pose; the whole part of the seed is ten times the speed in Hz
      const way = vec3(attribute('uv', 'vec2'), attribute('mat2', 'vec2').x), at = (t: any) => { const a = t.mul(T.floor(B.w)).mul(0.62832).add(fract(B.w).mul(6.2832)); return g.add(way.mul(sin(a).add(sin(a.mul(0.37).add(fract(B.w).mul(40))).mul(0.35)).mul(0.37).add(0.5))) }
      const w = spin(at(uTime).mul(B.xyz), A.w).add(A.xyz).toVar(); positionPrevious.assign(spin(at(uBefore).mul(B.xyz), A.w).add(A.xyz)); return w
    }
    if (moving === 'spin') { const at = (t: any) => spin(b.mul(B.xyz), A.w.add(t.mul(B.w).mul(6.2832))).add(A.xyz), w = at(uTime).toVar(); positionPrevious.assign(at(uBefore)); return w }      // fans: the seed is how many turns a second
    const l = spin(b.mul(B.xyz), A.w).toVar()
    if (foliage) {                                              // trunk leans with the wind, leaves flutter
      const k = g.y.mul(g.y).mul(0.0011), ph = A.x.mul(0.31).add(A.z.mul(0.17)), leaf = attribute('mat2', 'vec2').x.sub(LEAF).abs().lessThan(0.5)
      l.addAssign(uWind.mul(k).mul(sin(uTime.mul(1.3).add(ph)).mul(0.45).add(0.75)))
      l.addAssign(select(leaf, vec3(sin(uTime.mul(6.1).add(g.x.mul(9)).add(ph)), sin(uTime.mul(7.7).add(g.z.mul(8))), cos(uTime.mul(5.3).add(g.y.mul(9)))).mul(0.014).mul(uWind.length().mul(0.4).add(0.5)), vec3(0)))
    }
    const w = l.add(A.xyz)
    if (moving) { const Pp = attribute('iP', 'vec4'); positionPrevious.assign(spin(b.mul(B.xyz), Pp.w).add(Pp.xyz)) } else positionPrevious.assign(w)
    return w
  })()
}
function material(moving: Moving, foliage: boolean) {
  const m = new THREE.MeshBasicNodeMaterial({ fog: false, side: THREE.DoubleSide }); m.positionNode = placement(moving, foliage)
  const B = varying(attribute('iB', 'vec4')), yaw = varying(moving === 'spin' ? attribute('iA', 'vec4').w.add(uTime.mul(attribute('iB', 'vec4').w).mul(6.2832)) : attribute('iA', 'vec4').w), nl = varying(attribute('nrm3', 'vec3')), tint = varying(attribute('tint', 'vec3')), crowd = moving === 'sway', M = crowd ? vec2(LEAF, 0.85) : varying(attribute('mat2', 'vec2')), dress = crowd ? varying(attribute('mat2', 'vec2').y) : float(0), uvv = crowd ? vec2(0) : varying(attribute('uv', 'vec2')), lp = moving || foliage ? vec3(0) : varying(attribute('position', 'vec3')), bodyCol = moving || !foliage ? varying(attribute('iC', 'vec4')) : vec3(1)
  if (foliage) m.maskNode = Fn(() => round(M.x).notEqual(LEAF).or(leafMask(uvv)))()
  m.colorNode = Fn(() => {
    const code = round(M.x).toVar(), n = normalize(spin(nl.div(max(B.xyz, 0.01)), yaw)).toVar(), col = vec3(0).toVar(), P = positionWorld, seed = B.w
    if (foliage) {
      If(code.equal(LEAF), () => {
        if (WX.trees === 'bare') { const s = WX.snow ? smoothstep(DEEP ? 0.30 : 0.52, DEEP ? 0.52 : 0.72, vnoise(P.mul(vec3(5, 5, 5)).xz.add(P.y.mul(4)))) : float(0); col.assign(shade({ n, albedo: mix(vec3(0.115, 0.09, 0.07), vec3(0.78, 0.82, 0.88), s), rough: 0.95 })); return }
        const t = fract(seed.mul(7.13)), lum = texture(foliageTex, uvv).x, v = vnoise(P.xz.mul(0.9).add(P.y)).sub(0.5).mul(0.35)
        const k = clamp(t.add(v), 0, 1), c = (WX.trees === 'summer' ? mix(vec3(0.055, 0.105, 0.016), vec3(0.135, 0.185, 0.030), k) : mix(mix(vec3(0.10, 0.13, 0.018), vec3(0.46, 0.27, 0.022), smoothstep(0.05, 0.45, k)), mix(vec3(0.50, 0.17, 0.016), vec3(0.27, 0.055, 0.015), smoothstep(0.75, 1, k)), smoothstep(0.45, 0.8, k))).mul(lum.mul(lum).mul(2.2))
        const inner = smoothstep(1.5, 4.6, vec2(uvv.x, 0).length().mul(0).add(P.y.sub(0))).mul(0.45).add(0.55)
        col.assign(shade({ n, albedo: c, rough: 0.6, f0: vec3(0.03), ao: inner, trans: c.mul(vec3(1.25, 1.05, 0.55)).mul(1.15) }))
      }).Else(() => { const u = vec2(P.x.add(P.z), P.y).div(1.2); const snow = WX.snow ? smoothstep(0.35, 0.65, n.y) : float(0), frond = tint.y.greaterThan(tint.x.mul(1.1)), V = viewDir(), nn = select(frond.and(dot(n, V).lessThan(0)), n.negate(), n), a = tint.mul(select(frond, vec3(fract(seed.mul(5.31)).mul(0.5).add(0.75)), detail(u, int(LAYER.bark)))).mul(float(1).sub(snow)).add(vec3(0.80, 0.84, 0.90).mul(snow)).toVar()      // palm fronds are modelled leaf by leaf
        col.assign(shade({ n: nn, albedo: a, rough: select(frond, 0.5, 0.95), trans: select(frond, a.mul(vec3(1.3, 1.1, 0.5)), vec3(0)) })) })
    } else {
      const V = viewDir().toVar(), nn = n.mul(select(dot(n, V).lessThan(0), -1, 1)).toVar(), near = T.cameraPosition.sub(P).length().lessThan(140)
      const paint = code.equal(PAINT), glass = code.equal(GLASS), metal = code.equal(METAL), cloth = code.equal(CLOTH), person = cloth.or(bodyCol.a.sub(0.8).abs().lessThan(0.05))
      const grit = detail(select(abs(nn.y).greaterThan(0.6), P.xz, vec2(P.x.add(P.z), P.y)).div(1.7), int(LAYER.concrete)).mul(0.55).add(0.45)
      // monument stone: soot and shade where the sculptor's model says rain does not reach, courses of blocks on plain walls, warm floodlights from below after sunset
      const stone = code.greaterThan(FLOOD - 0.5), dirt = moving ? float(0) : select(stone, uvv.x, 0).toVar(), carved = tint.mul(grit.mul(0.3).add(0.72)).toVar()
      if (!moving) If(stone, () => {      // moving things have no room for another vertex buffer (the limit is 8), and are never built of stone
        const h = select(abs(nl.x).greaterThan(abs(nl.z)), lp.z, lp.x), up = abs(nl.y), row = lp.y.div(0.62), br = vec2(h.div(1.45).add(T.floor(row).mod(2).mul(0.5)), row), id = T.floor(br), e = min(fract(br), float(1).sub(fract(br))).mul(vec2(1.45, 0.62)), far = T.cameraPosition.sub(P).length(), w = max(far.mul(0.0011), 0.012)
        const joint = max(smoothstep(w, w.mul(0.3), e.x), smoothstep(w, w.mul(0.3), e.y)).mul(smoothstep(130, 25, far)).mul(0.42), plain = code.equal(FLOOD).and(up.lessThan(0.5)).select(1, 0)
        const streak = smoothstep(0.5, 0.95, vnoise(vec2(h.mul(1.3), lp.y.mul(0.07)))).mul(0.22).mul(float(1).sub(up))
        carved.mulAssign(float(1).sub(joint.mul(plain)).mul(fract(sin(dot(id, vec2(12.99, 78.23))).mul(43758.5)).sub(0.5).mul(0.13).mul(plain).add(1)).mul(float(1).sub(streak)).mul(mix(vec3(1), vec3(0.42, 0.39, 0.36), dirt)))
      })
      const alb = select(stone, carved, select(paint, bodyCol.rgb, select(cloth, bodyCol.rgb.mul(tint).mul(1.2), select(metal, tint.mul(0.25), select(code.equal(MATTE), tint.mul(grit), crowd ? mix(tint, bodyCol.rgb.mul(dot(tint, vec3(0.6, 1.4, 0.5)).add(0.35)), dress.mul(select(bodyCol.r.lessThan(0), 0, 0.85))) : tint))))), f0 = select(metal, tint, select(glass, vec3(0.08), vec3(0.04))), gloss = paint.or(glass)
      const along = select(abs(nl.x).greaterThan(abs(nl.z)), lp.z, lp.x), pool = cos(along.mul(6.2832 / 5.6)).mul(0.5).add(0.5), climb = lp.y.mul(0.09).add(0.6)
      const flood = WX.night && !moving ? mix(vec3(1), vec3(0.45), smoothstep(0.55, 0.85, tint.g)).mul(mix(0.42, 1, smoothstep(0.10, 0.34, tint.g))).mul(mix(vec3(1, 0.56, 0.22), vec3(1, 0.70, 0.40), clamp(lp.y.div(45), 0, 1)).mul(exp(lp.y.mul(-0.05)).mul(mix(1, pool, float(1).div(climb.mul(climb).add(1)))).mul(1.9).add(0.42)).mul(float(1).sub(dirt.mul(0.9))).mul(mix(nn.y.mul(-0.5).add(0.62), 0.05, smoothstep(0.15, 0.85, nn.y))).mul(1.5)) : vec3(0)
      const em = select(stone, carved.mul(flood).mul(select(tint.g.greaterThan(tint.r.mul(1.3)), vec3(0.34, 0.50, 0.95), vec3(1))), select(code.equal(HEAD), vec3(34, 28, 20).mul(max(dot(nn, V), 0.1)), select(code.equal(TAIL), vec3(3.4, 0.10, 0.05), select(code.equal(SIGN), tint.mul(3.2), vec3(0)))).mul(select(code.equal(SIGN), select(bodyCol.a.lessThan(0), bodyCol.a.negate(), 1), max(bodyCol.a, 0)))).toVar()      // a negative strength dims signs and lit windows instead of lamps
     
      if ((!moving || crowd) && WX.lamps) em.addAssign(alb.mul(vec3(1, 0.60, 0.29)).mul(vec3(...LAMP)).mul(nn.y.mul(0.35).add(0.65)).mul(0.36 * WX.lamps).mul(clamp(bodyCol.a.sub(1), 0, 1)))      // under the lamps of a terrace
      // the same film of rain on everything that faces up: reflective all over, a sharper mirror where it stands deeper
      const white = WX.snow ? snowCover(nn.y, P.xz).mul(moving ? (DEEP ? smoothstep(0.90, 0.97, nn.y).mul(smoothstep(1.2, 1.5, P.y)).mul(0.85) : 0) : 1).mul(select(code.equal(HEAD).or(code.equal(TAIL)).or(code.equal(SIGN)).or(person), 0, 1)).toVar() : float(0)      // parked cars, railings and roof plant are snowed in; traffic has shaken it off, or carries a little on the roof
      const flat = WX.wet ? smoothstep(0.8, 0.97, nn.y).mul(select(gloss.or(person), 0, 1)).toVar() : float(0), deep = smoothstep(0.32, 0.72, vnoise(P.xz.mul(1.7).add(3)).mul(0.7).add(vnoise(P.xz.mul(6.1)).mul(0.3))).toVar()
      const grain = vec3(vnoise(P.xz.mul(47)).sub(0.5), 0, vnoise(P.zx.mul(47)).sub(0.5)).mul(mix(0.10, 0.012, deep)), wn = (WX.snow ? normalize(mix(nn, snowNormal(nn, P.xz, T.cameraPosition.sub(P).length().lessThan(12).select(1, 0)), white)) : normalize(nn.add(grain.mul(flat)))).toVar()
      col.assign(shade({ n: wn, ng: nn, albedo: mix(alb.mul(vnoise(P.xz.add(P.y).mul(2)).mul(0.25).add(0.85)).mul(mix(1, mix(0.50, 0.38, deep), flat)), snowAlbedo(P.xz), white), rough: mix(mix(M.y, mix(0.26, 0.09, deep), flat), 0.9, white), f0, ao: float(1).sub(dirt.mul(0.7)), spec: undefined }).add(em))
      if (WX.wet) If(flat.greaterThan(0.02).and(near), () => { const F = float(0.03).add(float(0.97).mul(T.pow(float(1).sub(max(dot(wn, V), 0.02)), 4.5))); col.addAssign(skyRadiance(V.negate().reflect(wn), mix(3.5, 1, deep)).min(12).mul(F).mul(flat).mul(mix(0.7, 1, deep))); col.assign(withMirror(col, wn, deep, V)) })
      If(gloss.and(near), () => { const F = schlick(f0, max(dot(nn, V), 0.02)); col.addAssign(reflectCity(P.add(vec3(0, 0.5, 0)), V.negate().reflect(nn), ign(), float(1)).mul(F).mul(0.85).mul(float(1).sub(white))) })
    }
    if (LAKE && !moving && !foliage) col.assign(select(bodyCol.r.greaterThan(1.5), ledWall(col, P, n), col))
    return min(col, vec3(500))
  })()
  return m
}
function depthMat(moving: Moving, foliage: boolean) {
  const m = new THREE.MeshBasicNodeMaterial({ fog: false, side: THREE.DoubleSide }); m.positionNode = placement(moving, foliage)
  if (foliage) { const M = varying(attribute('mat2', 'vec2')), u = varying(attribute('uv', 'vec2')); m.maskNode = Fn(() => round(M.x).notEqual(LEAF).or(leafMask(u)))() }
  return m
}
const mats: Record<string, THREE.Material> = {}
const matFor = (moving: Moving, foliage: boolean, depth: boolean) => mats[`${moving}${foliage}${depth}`] ??= depth ? depthMat(moving, foliage) : material(moving, foliage)

export class Batch {
  mesh: THREE.Mesh; caster?: THREE.Mesh; geo: THREE.InstancedBufferGeometry; A: Float32Array; B: Float32Array; C: Float32Array; P?: Float32Array; n = 0; cap: number
  constructor(src: THREE.BufferGeometry, cap: number, moving: Moving = false, foliage = false, shadow?: THREE.Scene, visible?: THREE.Scene, order = 1) {
    const g = this.geo = new THREE.InstancedBufferGeometry(); g.index = src.index; for (const k in src.attributes) g.setAttribute(k, src.attributes[k]); this.cap = cap
    const mk = (name: string) => { const a = new Float32Array(cap * 4), b = new THREE.InstancedBufferAttribute(a, 4); g.setAttribute(name, b); return a }
    this.A = mk('iA'); this.B = mk('iB'); this.C = foliage ? new Float32Array(0) : mk('iC'); if (moving && moving !== 'sway' && moving !== 'spin') this.P = mk('iP'); g.instanceCount = 0
    this.mesh = new THREE.Mesh(g, matFor(moving, foliage, false)); this.mesh.frustumCulled = false; this.mesh.renderOrder = order; visible?.add(this.mesh)
    if (shadow) { const s = new THREE.Mesh(g, matFor(moving, foliage, true)); s.frustumCulled = false; shadow.add(s); this.caster = s }
  }
  show(on: boolean) { this.mesh.visible = on; if (this.caster) this.caster.visible = on }
  name(n: string) { this.mesh.name = n; return this }
  reset() { this.n = 0 }
  push(x: number, y: number, z: number, r: number, sx: number, sy: number, sz: number, seed: number, c?: ArrayLike<number>, prev?: ArrayLike<number>) {
    if (this.n >= this.cap) return; const o = this.n++ * 4; this.A[o] = x; this.A[o + 1] = y; this.A[o + 2] = z; this.A[o + 3] = r; this.B[o] = sx; this.B[o + 1] = sy; this.B[o + 2] = sz; this.B[o + 3] = seed
    if (c && this.C.length) { this.C[o] = c[0]; this.C[o + 1] = c[1]; this.C[o + 2] = c[2]; this.C[o + 3] = c[3] } if (prev && this.P) { this.P[o] = prev[0]; this.P[o + 1] = prev[1]; this.P[o + 2] = prev[2]; this.P[o + 3] = prev[3] }
  }
  /** Uploads what was pushed. Not marked as dynamic: three.js sends dynamic attributes again every frame, changed or not. */
  commit() { this.geo.instanceCount = this.n; this.show(this.n > 0); if (!this.n) return; for (const k of ['iA', 'iB', 'iC', 'iP']) { const a = this.geo.attributes[k] as THREE.InstancedBufferAttribute; if (a) { a.clearUpdateRanges(); a.addUpdateRange(0, this.n * 4); a.needsUpdate = true } } }
}

/** Where the launch deck meets the landmark's wall, at floor level, and the way it faces: within a few degrees of the sun. */
export const BALCONY = new THREE.Vector3(...DECK.deck), BALCONY_OUT = new THREE.Vector3(...DECK.out).normalize()
export const PAINTS = [[0.02, 0.02, 0.022], [0.55, 0.55, 0.54], [0.30, 0.31, 0.32], [0.10, 0.105, 0.11], [0.03, 0.05, 0.11], [0.20, 0.02, 0.018], [0.42, 0.40, 0.36], [0.06, 0.065, 0.07], [0.05, 0.08, 0.06]]
/** What people wear, and what cafes put up. */
export const CLOTHES = [[0.025, 0.027, 0.032], [0.05, 0.06, 0.09], [0.42, 0.40, 0.36], [0.60, 0.59, 0.56], [0.16, 0.025, 0.02], [0.10, 0.14, 0.22], [0.22, 0.17, 0.11], [0.055, 0.09, 0.06], [0.33, 0.22, 0.05], [0.12, 0.12, 0.125], [0.30, 0.12, 0.10], [0.14, 0.22, 0.30]]
const AWNINGS = [[0.30, 0.02, 0.018], [0.58, 0.52, 0.42], [0.02, 0.09, 0.045], [0.02, 0.03, 0.09], [0.62, 0.60, 0.56], [0.36, 0.10, 0.02], [0.05, 0.05, 0.052], [0.58, 0.52, 0.42], [0.30, 0.02, 0.018], [0.10, 0.02, 0.03]], BLANKETS = [[0.20, 0.045, 0.04], [0.08, 0.12, 0.22], [0.34, 0.29, 0.21], [0.09, 0.15, 0.09], [0.24, 0.23, 0.22]], CHAIRS = [[0.22, 0.13, 0.06], [0.05, 0.05, 0.052], [0.34, 0.25, 0.14], [0.10, 0.03, 0.02]]
/** How brightly the lit parts of a thing shine; the van's lamps are off. */
const GLOW: Record<string, number> = { delivery: 0.02, column: WX.night ? -0.16 : -0.7, poster: WX.night ? -0.22 : -0.9, vending: WX.night ? -0.45 : -0.9, shed: WX.night ? -0.6 : -1, docks: WX.night ? -0.35 : -0.8, subway: WX.night ? -0.55 : -1 }
const VANS = [0, 1, 2, 3].map(i => `van${i}`), CELL = 90, SIGNS = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9], PEOPLE = [0, 1, 2, 3], LITE = ['parked', 'delivery', 'guest', 'waiting', 'cafe2', 'cafe4'], CROWD = ['guest', 'stand', 'fan', 'lawn', 'sat']
const h = (i: number) => { const x = Math.sin(i * 127.1 + 311.7) * 43758.5453; return x - Math.floor(x) }

/** A tree for the far distance: a third of the leaf cards, enlarged to cover the same area, and only the thicker wood. Parks hold thousands of trees, and most triangles of the
 *  full model would be smaller than a pixel there. Null for trees without leaf cards (palms). */
function thin(g: THREE.BufferGeometry, keep = 3, wooden = 5) {
  const I = g.index!.array, P = g.attributes.position, M = g.attributes.mat2, cards: number[][] = [], wood: { t: number[], a: number }[] = [], v = [0, 1, 2].map(() => new THREE.Vector3())
  for (let i = 0; i < I.length; i += 3) {
    if (Math.round(M.getX(I[i])) === LEAF) { const q = cards.at(-1); if (q && q.length === 3 && I[i] >= q[0] && I[i] <= q[0] + 3) q.push(I[i], I[i + 1], I[i + 2]); else cards.push([I[i], I[i + 1], I[i + 2]]); continue }
    const t = [I[i], I[i + 1], I[i + 2]]; t.forEach((k, j) => v[j].fromBufferAttribute(P, k)); wood.push({ t, a: v[1].sub(v[0]).cross(v[2].sub(v[0])).length() })
  }
  if (!cards.length) return null
  const pos = new Float32Array(P.array), idx: number[] = [], c = new THREE.Vector3(), grow = Math.sqrt(keep)
  cards.forEach((q, n) => { if (n % keep) return; const u = [...new Set(q)]; c.set(0, 0, 0); for (const k of u) c.add(v[0].fromBufferAttribute(P, k)); c.divideScalar(u.length); for (const k of u) { v[0].fromBufferAttribute(P, k).sub(c).multiplyScalar(grow).add(c).toArray(pos, k * 3) } idx.push(...q) })
  wood.sort((a, b) => b.a - a.a).slice(0, Math.ceil(wood.length / wooden)).forEach(w => idx.push(...w.t))
  // only the vertices still in use
  const o = new THREE.BufferGeometry(), used = [...new Set(idx)], at = new Map(used.map((k, i) => [k, i]))
  for (const k in g.attributes) { const a = g.attributes[k] as THREE.BufferAttribute, src = k === 'position' ? pos : a.array, n = a.itemSize, d = new Float32Array(used.length * n); used.forEach((q, i) => { for (let j = 0; j < n; j++) d[i * n + j] = src[q * n + j] }); o.setAttribute(k, new THREE.BufferAttribute(d, n)) }
  o.setIndex(idx.map(k => at.get(k)!)); return o
}

type Kind = { near?: string[], mid?: string[], far?: string[], /** beyond split3 */ rest?: string[], split: number, split2?: number, split3?: number, max: number, foliage?: boolean, caps: [number, number], order?: number, moving?: Moving }
/** Static props. Lists are rebuilt only when the camera has moved a few metres. */
export function makeProps(scene: THREE.Scene, city: City, models: Models) {
  const box = new THREE.BoxGeometry(1, 1, 1).translate(0, 0.5, 0), nb = box.attributes.position.count, fill = (v: number[]) => new THREE.BufferAttribute(new Float32Array(Array.from({ length: nb }, () => v).flat()), v.length)
  box.setAttribute('nrm3', box.attributes.normal); box.setAttribute('tint', fill([0.40, 0.41, 0.42])); box.setAttribute('mat2', fill([MATTE, 0.6])); box.deleteAttribute('normal'); models.box = box
  const thinned = [0, 1, 2].map(i => thin(models[`treefar${i}`])), few = thinned.every(Boolean); if (few) thinned.forEach((g, i) => { models[`treemin${i}`] = g!; models[`treetiny${i}`] = thin(models[`treefar${i}`], 9, 18)! })
  const kinds: Record<string, Kind> = {
    tree: { near: ['tree0', 'tree1', 'tree2'], ...(few ? { mid: ['treefar0', 'treefar1', 'treefar2'], far: ['treemin0', 'treemin1', 'treemin2'], split2: 230, rest: ['treetiny0', 'treetiny1', 'treetiny2'], split3: 430 } : { far: ['treefar0', 'treefar1', 'treefar2'] }), split: 120, max: 1300, foliage: true, caps: [900, 8000] },
    tank: { near: ['tank'], far: ['tankfar'], split: 200, max: 1800, caps: [400, 1600] }, bulkhead: { near: ['bulkhead'], split: 1800, max: 1800, caps: [6000, 0] },
    hvac: { near: ['hvac'], far: ['box'], split: 130, max: 1000, caps: [1500, 14000] }, vent: { near: ['vent'], split: 260, max: 260, caps: [4000, 0] },
    unit: { near: ['unit'], far: ['unitlo'], split: 100, max: 1000, caps: [800, 9000] }, cond: { near: ['cond'], far: ['condlo'], split: 90, max: 900, caps: [500, 4000] }, tower: { near: ['tower'], far: ['towerlo'], split: 150, max: 1400, caps: [200, 1000] },
    blades: { near: ['blades'], split: 190, max: 190, caps: [2000, 0], moving: 'spin' }, blades4: { near: ['blades4'], split: 420, max: 420, caps: [500, 0], moving: 'spin' },
    lamp: { near: ['lamp'], split: 520, max: 520, caps: [5200, 0] }, signal: { near: [`signal_${chosen}`], split: 420, max: 420, caps: [1400, 0] },
    parked: { near: ['sedan', 'suv'], mid: ['sedanlo', 'suvlo'], far: ['sedanfar', 'suvfar'], split: 45, split2: 190, max: 1000, caps: [250, 9000] },
    // things on the pavement (scripts/furniture.py)
    delivery: { near: VANS, mid: VANS.map(v => `${v}lo`), far: VANS.map(v => `${v}far`), split: 45, split2: 190, max: 1000, caps: [60, 500] }, foodtruck: { near: ['foodtruck'], split: 700, max: 700, caps: [100, 0] },
    hydrant: { near: ['hydrant'], split: 170, max: 170, caps: [120, 0] }, bin: { near: ['bin'], split: 170, max: 170, caps: [300, 0] }, bench: { near: ['bench'], split: 240, max: 240, caps: [900, 0] }, postbox: { near: ['postbox'], split: 240, max: 240, caps: [100, 0] },
    subway: { near: ['subway'], far: ['subwaylo'], split: 80, max: 520, caps: [30, 160] }, column: { near: ['column'], far: ['columnlo'], split: 110, max: 700, caps: [30, 60] }, poster: { near: ['poster'], split: 420, max: 420, caps: [200, 0] }, docks: { near: ['docks'], far: ['dockslo'], split: 55, max: 420, caps: [20, 120] },
    vending: { near: ['vending'], far: ['vendinglo'], split: 60, max: 520, caps: [60, 700] }, cart: { near: ['cart'], split: 420, max: 420, caps: [80, 0] }, shed: { near: ['shed'], far: ['shedlo'], split: 90, max: 900, caps: [80, 420] }, escape: { near: ['escape'], far: ['escapelo'], split: 60, max: 480, caps: [260, 2400] },
    chimney: { near: ['chimney'], split: 900, max: 900, caps: [9000, 0] },
    sign: { near: SIGNS.map(i => `sign${i}`), far: SIGNS.map(i => `signfar${i}`), split: 230, max: 1100, caps: [500, 1600] },
    shelter: { near: ['shelter'], split: 520, max: 520, caps: [400, 0] }, pole: { near: ['pole'], split: 520, max: 520, caps: [900, 0] }, wire: { near: ['wire'], split: 280, max: 280, caps: [1500, 0] },
    waiting: { near: PEOPLE.map(i => `walk${i}`), far: PEOPLE.map(i => `walk${i}lo`), split: 42, max: 340, caps: [80, 400] },
    ...(TERRACES ? {
      cafe2: { near: ['cafe2'], far: ['cafe2lo'], split: 45, max: 340, caps: [300, 2400] }, cafe4: { near: ['cafe4'], far: ['cafe4lo'], split: 45, max: 340, caps: [300, 2400] },
      guest: { near: PEOPLE.map(i => `sit${i}`), far: PEOPLE.map(i => `sit${i}lo`), split: 42, max: 340, caps: [250, 1500] },
      parasol: { near: ['parasol'], split: 700, max: 700, caps: [1200, 0] }, awning: { near: ['awning'], split: 600, max: 600, caps: [1200, 0] },
    } : {}),
  }
  if (EVENING) {
    const crowd = (n: string[], max: number, near: number, far: number): Kind => ({ near: n, mid: n.map(m => `${m}mid`), far: n.map(m => `${m}lo`), split: 13, split2: 46, max, caps: [near, far], moving: 'sway' }), of = (n: string, l: number[]) => l.map(i => n + i)
    kinds.guest = crowd(of('table', [0, 1, 2, 3, 4, 5]), 360, 80, 1500); kinds.sat = crowd(of('table', [3, 4, 5]), 420, 60, 500); kinds.fan = crowd([...of('fan', [0, 1, 2, 3, 4, 5]), ...(chosen === 'dubai' ? ['gulf0', 'gulf1'] : [])], 900, 120, 2200); kinds.lawn = crowd(of('lawn', [0, 1, 2, 3, 4, 5]), 380, 80, 900)
    kinds.stand = crowd([...of('stand', [0, 1, 2, 3]), ...(chosen === 'dubai' ? ['gulf0', 'gulf1', 'gulf0'] : [])], 460, 80, 1500); kinds.picnic = { near: ['picnic'], split: 260, max: 260, caps: [900, 0] }
  }
  if (DEEP) {
    delete kinds.docks      // Helsinki's city bikes are away from November to March
    Object.assign(kinds.parked, { near: ['sedansnow', 'suvsnow'], mid: ['sedanlosnow', 'suvlosnow'] }); kinds.shelter.near = ['sheltersnow']; const w = (s: string) => PEOPLE.map(i => `walk${i}w${s}`); Object.assign(kinds.waiting, { near: w(''), far: w('lo') })
    kinds.bank = { near: [0, 1, 2].map(i => `bank${i}`), far: [0, 1, 2].map(i => `bank${i}lo`), split: 55, max: 520, caps: [350, 6000] }
  }
  // the blades of every fan, a little below its rim; no two turn at quite the same speed
  if (city.props.cond) { const big: number[] = [], small: number[] = []; for (const f of fansOf(city)) (f.r > 0.9 ? big : small).push(f.x, f.y - (f.r > 0.9 ? 0.26 : 0.07), f.z, f.seed * 6.28, f.r * 0.96, f.r * 0.96, f.r * 0.96); city.props.blades = new Float32Array(small); city.props.blades4 = new Float32Array(big) }
  const sets = Object.entries(kinds).filter(([k]) => city.props[k]?.length).map(([k, d]) => {
    const src = city.props[k], near = d.near!.map(m => new Batch(models[m], d.caps[0], d.moving ?? false, d.foliage, undefined, scene, 1).name(k === 'parked' ? 'car' : k)), far = (d.far ?? []).map(m => new Batch(models[m], d.caps[1], d.moving ?? false, d.foliage, undefined, scene, 1).name(k === 'parked' ? 'car' : k === 'tree' ? 'treefar' : m))
    // everything static goes into the baked sun map exactly once, at full detail
    if (!d.moving && k !== 'vent' && k !== 'wire' && k !== 'picnic' && !(WX.night && LITE.includes(k) && k !== 'parked' && k !== 'delivery')) for (let v = 0; v < near.length; v++) { const b = new Batch(models[LITE.includes(k) ? d.far![v] : d.near![v]], src.length / 7, false, d.foliage, cityMap.scene); for (let i = 0; i < src.length / 7; i++) if (i % near.length === v) { const o = i * 7; b.push(src[o], src[o + 1], src[o + 2], src[o + 3], src[o + 4], src[o + 5], src[o + 6], h(i)) } b.commit() }
    const mid = (d.mid ?? []).map(m => new Batch(models[m], k === 'tree' ? 4000 : d.moving ? 500 : 2500, d.moving ?? false, d.foliage, undefined, scene, 1).name(k === 'tree' ? 'treefar' : '')), rest = (d.rest ?? []).map(m => new Batch(models[m], d.caps[1], false, d.foliage, undefined, scene, 1).name('treetiny')), cells = new Map<number, number[]>()
    for (let i = 0; i < src.length / 7; i++) { const key = (Math.floor(src[i * 7] / CELL) + 64) * 128 + Math.floor(src[i * 7 + 2] / CELL) + 64; let c = cells.get(key); if (!c) cells.set(key, c = []); c.push(i) }
    const grid = [...cells.values()].map(ids => { const b = new THREE.Box3(); for (const i of ids) b.expandByPoint(new THREE.Vector3(src[i * 7], src[i * 7 + 1], src[i * 7 + 2])); b.min.subScalar(5); b.max.addScalar(12); return { ids, box: b } })
    return { src, near, mid, far, rest, d, k, grid }
  })
  const swaps: { x: number; z: number; near: THREE.Mesh; far: THREE.Mesh }[] = []      // monuments with a simpler model for the distance
  for (const l of LANDMARKS) { const m = new Batch(models[l.model], 1, false, false, cityMap.scene, scene, 0); m.push(l.at[0], l.at[1], l.at[2], l.yaw, 1, 1, 1, 0, [l.model === 'burj' ? 2 : 1, 1, 1, 1]); m.commit()
    const f = l.far; if (f) { const b = new Batch(models[f], 1, false, false, undefined, scene, 0); b.push(l.at[0], l.at[1], l.at[2], l.yaw, 1, 1, 1, 0, [1, 1, 1, 1]); b.commit(); b.mesh.visible = false; swaps.push({ x: l.at[0], z: l.at[2], near: m.mesh, far: b.mesh }) } }
  { const b = new Batch(models[CITY.balcony], 1, false, false, cityMap.scene, scene, 0); b.push(BALCONY.x, BALCONY.y, BALCONY.z, Math.atan2(-BALCONY_OUT.z, BALCONY_OUT.x), 1, 1, 1, 0, [1, 1, 1, 1]); b.commit() }
  const c = [0, 0, 0, 0], fr = new THREE.Frustum(), pm = new THREE.Matrix4(), wide = new THREE.PerspectiveCamera(), last = new THREE.Vector3(1e9, 0, 0), lastQ = new THREE.Quaternion()
  let next = sets.length
  return {
    update(cam: THREE.PerspectiveCamera) {
      // lists are gathered for a slightly wider view than the camera's, so they stay valid for several frames
      for (const s of swaps) { const near = Math.hypot(cam.position.x - s.x, cam.position.y, cam.position.z - s.z) < 480; s.near.visible = near; s.far.visible = !near }
      const p = cam.position, moved = last.distanceToSquared(p); if (next >= sets.length && moved < 9 && lastQ.angleTo(cam.quaternion) < 0.07) return
      if (next >= sets.length) { last.copy(p); lastQ.copy(cam.quaternion); next = 0 }      // and are renewed a few kinds per frame, so no single frame pays for all
      const upto = moved > 400 ? sets.length : Math.min(sets.length, next + 3)
      wide.fov = Math.min(150, cam.getEffectiveFOV() + 14); wide.aspect = cam.aspect * 1.1; wide.near = 0.05; wide.far = 5000; wide.updateProjectionMatrix(); wide.position.copy(p); wide.quaternion.copy(cam.quaternion); wide.updateMatrixWorld(); fr.setFromProjectionMatrix(pm.multiplyMatrices(wide.projectionMatrix, wide.matrixWorldInverse))
      for (; next < upto; next++) {
        const { src, near, mid, far, rest, d, k, grid } = sets[next]
        for (const l of [near, mid, far, rest]) for (const b of l) b.reset()
        const K = detail3d.k, max = d.max * K, m2 = max * max, s2 = (d.split * K) ** 2, s3 = ((d.split2 ?? 0) * K) ** 2, s4 = rest.length ? ((d.split3 ?? 0) * K) ** 2 : Infinity, nv = near.length
        for (const g of grid) {
          if (g.box.distanceToPoint(p) > max || !fr.intersectsBox(g.box)) continue
          for (const i of g.ids) {
            const o = i * 7, dx = src[o] - p.x, dy = src[o + 1] - p.y, dz = src[o + 2] - p.z, q = dx * dx + dy * dy + dz * dz; if (q > m2) continue
            const b = q < s2 || !far.length ? near[i % nv] : q < s3 ? mid[i % nv] : q < s4 ? far[i % nv] : rest[i % nv]
            let seed = h(i)
            if (d.moving === 'spin') { seed = (k === 'blades' ? 4.2 : 2.4) * (0.85 + seed * 0.3) * (i % 2 ? 1 : -1); c[0] = c[1] = c[2] = 1; c[3] = 0 }
            else if (d.moving) {      // own clothes or a colour from the list; how fast they move, and how much together
              const own = h(i * 5 + 3) < 0.25, w = CLOTHES[Math.floor(h(i * 7 + 2) * CLOTHES.length)], v = i % nv; c[0] = own ? -1 : w[0] * 1.5; c[1] = w[1] * 1.5; c[2] = w[2] * 1.5; c[3] = k === 'guest' || k === 'stand' ? 2 : k === 'fan' ? 0.8 : 1.5
              seed = k === 'fan' ? (v === 1 || v === 5 ? 20 : v === 0 || v === 3 ? 10 : v > 5 ? 4 : 9) + seed * 0.45 : k === 'stand' ? 3 + seed : 1 + seed
            } else if (k === 'parked') { const pc = PAINTS[Math.floor(h(i * 3 + 1) * PAINTS.length)]; c[0] = pc[0]; c[1] = pc[1]; c[2] = pc[2]; c[3] = 0.02 }
            else if (k === 'guest' || k === 'waiting') { const w = CLOTHES[Math.floor(h(i * 7 + 2) * CLOTHES.length)]; c[0] = w[0]; c[1] = w[1]; c[2] = w[2]; c[3] = k === 'waiting' ? 0.8 : 2 }
            else if (k === 'parasol' || k === 'awning') { const w = AWNINGS[Math.round((src[o + 5] - 1) / 0.004) % AWNINGS.length]; c[0] = w[0]; c[1] = w[1]; c[2] = w[2]; c[3] = 2 }      // the height carries the house colour
            else if (k === 'cafe2' || k === 'cafe4' || k === 'picnic') { const w = (k === 'picnic' ? BLANKETS : CHAIRS)[Math.floor(h(Math.floor(src[o] / 14) * 31 + Math.floor(src[o + 2] / 14)) * CHAIRS.length)]; c[0] = w[0]; c[1] = w[1]; c[2] = w[2]; c[3] = k === 'picnic' ? 1.5 : 2 }
            else { c[0] = c[1] = c[2] = 1; c[3] = GLOW[k] ?? 1 }
            b.push(src[o], src[o + 1], src[o + 2], src[o + 3], src[o + 4], src[o + 5], src[o + 6], seed, c)
          }
        }
        for (const l of [near, mid, far, rest]) for (const b of l) b.commit()
      }
    },
  }
}
export { h as hash }

/** Instances that change every frame, written to a different set of buffers each time. Overwriting what the GPU is still reading for the previous frame
 *  would make it finish that frame first, instead of working on two at once; that cost more than drawing the cars. */
export class Stream {
  ring: Batch[]; k = 0
  constructor(...a: ConstructorParameters<typeof Batch>) { this.ring = [0, 1, 2].map(() => new Batch(...a)) }
  name(n: string) { for (const b of this.ring) { b.name(n); b.show(false) } return this }
  reset() { this.ring[this.k].show(false); this.k = (this.k + 1) % 3; this.ring[this.k].reset() }
  push(...a: Parameters<Batch['push']>) { this.ring[this.k].push(...a) }
  commit() { this.ring[this.k].commit() }
}

/** The landmark as plain world-space triangles, for collisions. */
export function landmarkGeo(models: Models) {
  return LANDMARKS.filter(l => !l.ghost).map(l => { const g = new THREE.BufferGeometry(); const m = models[l.collide ?? l.model]; g.setAttribute('position', m.attributes.position.clone()); g.setIndex(m.index); g.applyMatrix4(new THREE.Matrix4().makeRotationY(l.yaw).setPosition(l.at[0], l.at[1], l.at[2])); g.computeBoundingBox(); return g })
}
