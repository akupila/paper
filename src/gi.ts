import * as THREE from 'three/webgpu'
import { T } from './tsl'
import { MAP, SUN, sunColor, sunDir } from './env'
import { skyRadiance, hazeRadiance } from './sky'
import { citySun1, citySunC } from './shadows'
import { hash12 } from './noise'
import { CITY, GRID } from './city'
import { WX, DEEP, LAMP } from './weather'
import { PHONE } from './touch'
import { once } from './phone'
const { Fn, vec2, vec3, vec4, float, uint, uvec3, int, uniform, texture, texture3D, textureStore, globalId, Loop, If, Break, sqrt, dot, max, min, mix, clamp, select, step, abs, normalize, smoothstep, exp } = T

/** Indirect light for the whole city: L1 spherical-harmonic radiance, traced once at load through the height field. */
const FINE = PHONE ? 2 : 1, NX = 448 / FINE, NY = (CITY.top > 500 ? 64 : 48) / FINE, H = CITY.top - 10
export let heightTex: THREE.DataTexture, albedoTex: THREE.Texture
let vol: any[] = []
/** Height of a texel of the map, while the city is being set up. */
export let cpuHeight: (i: number) => number
export const HRES = 4096
/** The heights are read while the city is set up, and never again. */
export const dropHeight = () => { cpuHeight = () => 0 }

export function halfToFloat(src: Uint16Array) { const o = new Float32Array(src.length); for (let i = 0; i < o.length; i++) o[i] = src[i] ? THREE.DataUtils.fromHalfFloat(src[i]) : 0; return o }
export function setHeight(src: Uint16Array, albedo: THREE.Texture) {
  cpuHeight = i => src[i] ? THREE.DataUtils.fromHalfFloat(src[i]) : 0
  const n = HRES / 2, half = new Uint16Array(n * n)
  for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) { const i = y * 2 * HRES + x * 2; half[y * n + x] = THREE.DataUtils.toHalfFloat(Math.max(cpuHeight(i), cpuHeight(i + 1), cpuHeight(i + HRES), cpuHeight(i + HRES + 1))) }
  heightTex = new THREE.DataTexture(half, n, n, THREE.RedFormat, THREE.HalfFloatType); heightTex.minFilter = heightTex.magFilter = THREE.NearestFilter; heightTex.needsUpdate = true; once(heightTex)
  albedoTex = albedo; albedo.colorSpace = THREE.SRGBColorSpace; albedo.flipY = false; albedo.minFilter = THREE.LinearFilter; albedo.generateMipmaps = false
}
export const mapUV = (p: any) => p.xz.div(MAP).add(0.5)
export const heightAt = (p: any) => texture(heightTex, mapUV(p)).level(0).x

const volUV = (p: any) => vec3(p.x.div(MAP).add(0.5), sqrt(clamp(p.y.div(H), 0, 1)), p.z.div(MAP).add(0.5))
/** Radiance arriving along `d`, and cosine-weighted irradiance / pi for normal `n`. */
export const giSample = (p: any) => { const c = volUV(p).toVar(); return [0, 1, 2].map(i => texture3D(vol[i], c).level(0).toVar()) }
export const giEval = (s: any[], d: any, k: number) => max(vec3(s[0].x.add(dot(s[0].yzw, d).mul(k)), s[1].x.add(dot(s[1].yzw, d).mul(k)), s[2].x.add(dot(s[2].yzw, d).mul(k))), vec3(s[0].x, s[1].x, s[2].x).mul(0.18).add(0.004))
export const irradiance = (p: any, n: any) => giEval(giSample(p.add(n.mul(6))), n, 0.667)

/** Light leaving the buildings through their windows, on average: shopfronts along the street, scattered rooms above. */
const GLOW = [1.0, 0.62, 0.32].map((v, i) => v * WX.glow * LAMP[i])
const glowMean = (h: any) => vec3(...GLOW).mul(select(h.y.lessThan(4.8), 0.62, 0.075))
/** The same light resolved into separate windows, for mirrors. */
const glowAt = (h: any, t: any) => {
  const u = h.x.mul(GRID[0]).add(h.z.mul(GRID[1])), v = h.z.mul(GRID[0]).sub(h.x.mul(GRID[1])), shop = h.y.lessThan(4.8), w = select(shop, 4.6, 3.1), c = T.floor(vec2(u, v).div(w)), k = hash12(c.add(T.floor(h.y.div(3.6)).mul(17.3)))
  const on = select(shop, step(0.2, k).mul(1.5), step(0.62, k).mul(k.mul(2).sub(0.9)).mul(smoothstep(0.42, 0.34, abs(h.y.div(3.6).fract().sub(0.5))))), tone = mix(vec3(...GLOW), vec3(1.0, 0.86, 0.68), k.mul(7.3).fract())
  return mix(tone.mul(on), glowMean(h), smoothstep(120, 420, t))
}

const HIT = (steps: number) => Fn(([o, d, jitter]: any) => {      // returns distance or -1
  const t = float(3).toVar(), res = float(-1).toVar(), prev = float(0).toVar()
  Loop({ start: int(0), end: int(steps), type: 'int', condition: '<' }, ({ i }: any) => {
    const p = o.add(d.mul(t.add(jitter.mul(t).mul(0.12)))).toVar()
    If(p.y.greaterThan(CITY.top + 5).or(abs(p.x).greaterThan(MAP / 2)).or(abs(p.z).greaterThan(MAP / 2)), () => { Break() })
    If(p.y.lessThan(max(heightAt(p), 0.02)), () => { res.assign(t); Break() })
    prev.assign(t); t.assign(t.mul(1.13).add(2.2))
  })
  If(res.greaterThan(0), () => {                                       // bisect for a crisp silhouette
    const a = prev.toVar(), b = res.toVar()
    Loop({ start: int(0), end: int(4), type: 'int', condition: '<' }, () => { const m = a.add(b).mul(0.5).toVar(), p = o.add(d.mul(m)); If(p.y.lessThan(max(heightAt(p), 0.02)), () => { b.assign(m) }).Else(() => { a.assign(m) }) })
    res.assign(b)
  })
  return res
})
export const traceCity = HIT(26)

export async function bakeGI(renderer: THREE.WebGPURenderer, progress: (f: number) => void) {
  const make = () => { const t = new (THREE as any).Storage3DTexture(NX, NY, NX); t.type = THREE.HalfFloatType; t.format = THREE.RGBAFormat; t.generateMipmaps = false; return t }
  const slab = uniform(0, 'uint'), RAYS = 160, trace = HIT(30)
  const build = (out: any[], prevVol: any[] | null) => Fn(() => {
    const id = uvec3(globalId.x, slab, globalId.y).toVar()
    const uvw = vec3(id).add(0.5).div(vec3(NX, NY, NX)), y = uvw.y.mul(uvw.y).mul(H)
    const p = vec3(uvw.x.sub(0.5).mul(MAP), y.max(1.2), uvw.z.sub(0.5).mul(MAP)).toVar()
    // probes buried in buildings borrow the nearest open position, which prevents dark leaks along walls
    If(heightAt(p).greaterThan(p.y), () => {
      const best = float(1e9).toVar(), o = p.toVar()
      Loop({ start: int(0), end: int(24), type: 'int', condition: '<' }, ({ i }: any) => {
        const a = float(i).mul(0.785398), r = float(i.div(8)).add(1).mul(9), q = o.add(vec3(a.cos().mul(r), 0, a.sin().mul(r)))
        If(heightAt(q).lessThan(p.y).and(r.lessThan(best)), () => { best.assign(r); p.assign(q) })
      })
    })
    const R = vec4(0).toVar(), G = vec4(0).toVar(), B = vec4(0).toVar()
    Loop({ start: int(0), end: int(RAYS), type: 'int', condition: '<' }, ({ i }: any) => {
      const cy = float(1).sub(float(i).add(0.5).mul(2 / RAYS)), a = float(i).mul(2.399963), s = sqrt(float(1).sub(cy.mul(cy)))
      const d = vec3(a.cos().mul(s), cy, a.sin().mul(s)).toVar(), L = vec3(0).toVar(), t = trace(p, d, float(0)).toVar()
      If(t.lessThan(0), () => { L.assign(select(d.y.greaterThan(0), skyRadiance(d, 5), skyRadiance(vec3(d.x, 0.01, d.z), 6).mul(0.42))) }).Else(() => {
        const h = p.add(d.mul(t)).toVar(), alb = texture(albedoTex, mapUV(h)).level(0).rgb.toVar()
        const roof = heightAt(h.sub(d.mul(3))).greaterThan(h.y.sub(4)).and(h.y.greaterThan(heightAt(h).sub(2.5)))
        const n = select(h.y.lessThan(1).or(roof), vec3(0, 1, 0), normalize(vec3(d.x.negate(), 0.0001, d.z.negate())))
        if (WX.snow) alb.assign(mix(alb, vec3(0.74, 0.78, 0.84), select(n.y.greaterThan(0.5), DEEP ? 0.9 : 0.72, 0)))
        const bp = h.sub(d.mul(2)).add(n.mul(2)), direct = sunColor.mul(max(dot(n, sunDir), 0)).mul(citySunC(bp)).div(3.14159)
        const amb = prevVol ? (() => { const c = volUV(bp.add(n.mul(6))), v = prevVol.map(q => texture3D(q, c).level(0)); return giEval(v, n, 0.667) })() : vec3(0.22, 0.24, 0.32)
        L.assign(alb.mul(direct.add(amb)).add(select(n.y.greaterThan(0.5), vec3(0), glowMean(h))))
      })
      R.addAssign(vec4(L.x, d.mul(L.x).mul(3))); G.addAssign(vec4(L.y, d.mul(L.y).mul(3))); B.addAssign(vec4(L.z, d.mul(L.z).mul(3)))
    })
    ;[R, G, B].forEach((c, i) => textureStore(out[i], id, c.div(RAYS)).toWriteOnly())
  })().compute([NX / 8, NX / 8, 1] as any, [8, 8, 1])
  let prev: any[] | null = null
  for (let bounce = 0; bounce < 3; bounce++) {
    const out = [make(), make(), make()], node = build(out, prev)
    for (let s = 0; s < NY; s++) { slab.value = s; renderer.compute(node); if (s % (FINE * 2 - 1) === 0 || s === NY - 1) { await (renderer.backend as any).device.queue.onSubmittedWorkDone(); progress((bounce * NY + s) / (3 * NY)) } }
    prev?.forEach(t => t.dispose()); prev = out; vol = out
  }
}

/** What a mirror pointing along `r` would show: sky, or the lit city approximated from the height field. */
export const reflectCity = Fn(([p, r, jitter, detail]: any) => {
  const col = skyRadiance(vec3(r.x, max(r.y, 0.004), r.z), 1).toVar(), t = float(-1).toVar()
  If(detail.greaterThan(0), () => { t.assign(traceCity(p, r, jitter)) })
  If(t.greaterThan(0), () => {
    const h = p.add(r.mul(t)).toVar(), alb = texture(albedoTex, mapUV(h.add(r.mul(1)))).level(0).rgb, n = normalize(vec3(r.x.negate(), 0.05, r.z.negate()))
    const q = h.sub(r.mul(1.5)), sun = sunColor.mul(max(dot(n, sunDir), 0)).mul(citySun1(q)).div(3.14159)
    const win = smoothstep(0.3, 0.36, abs(h.y.div(3.6).fract().sub(0.5))).mul(0.5).add(0.5)
    const fog = exp(t.negate().div(1800))
    col.assign(mix(hazeRadiance(normalize(vec3(r.x, 0.04, r.z))), alb.mul(sun.add(irradiance(q, n))).mul(win).add(select(heightAt(h.add(r)).greaterThan(h.y.add(1.5)), select(detail.greaterThan(0.75), glowAt(h, t), glowMean(h)), vec3(0))), fog))
  }).ElseIf(r.y.lessThan(0), () => { col.assign(giEval(giSample(p), r, 1).mul(0.8)) })
  return col
})
