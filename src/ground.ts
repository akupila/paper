import * as THREE from 'three/webgpu'
import { T } from './tsl'
import { foot, sunColor, sunDir, up, uTime, uMirror, MAP } from './env'
import { vnoise, hash12, ign } from './noise'
import { detail, nrm, LAYER } from './textures'
import { shade, viewDir, ggx } from './shading'
import { reflectCity, irradiance, heightAt, albedoTex, mapUV } from './gi'
import { skyRadiance } from './sky'
import { withMirror } from './mirror'
import { CITY, GRID } from './city'
import { WX, DEEP } from './weather'
import { snowAlbedo, snowNormal, grain } from './snow'
const { Fn, vec2, vec3, float, int, attribute, varying, positionWorld, If, floor, fract, max, abs, clamp, mix, select, smoothstep, dot, normalize, round, pow, exp, step, min, length, dFdx, dFdy, wgslFn } = T
const [ASPH, SIDE, GRASS, PAINT, , CURB, YELLOW, LAND, STEEL, BALLAST] = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9]

/** Water after the shower: a film over everything and puddles in the low spots. */
const rain = (xz: any, low: any) => { const pool = smoothstep(0.47, 0.60, vnoise(xz.mul(0.06).add(11)).mul(0.5).add(vnoise(xz.mul(0.33)).mul(0.32)).add(low.mul(0.18))).toVar(); return { pool, wet: max(pool, 0.55) } }
const LEAVES = WX.trees === 'autumn' ? CITY.leaves : 0
/** Share of the surroundings, a few steps away, that is not roadway: snow gets ploughed up against the kerb. */
const kerb = (P: any) => { const s = float(0).toVar(), j = ign().toVar(); for (let i = 0; i < 8; i++) { const a = j.add(i).mul(2.399963), r = j.mul(7.31).fract().add(i).div(8).sqrt().mul(3.6), c = T.texture(albedoTex, mapUV(P.add(vec3(a.cos().mul(r), 0, a.sin().mul(r))))).level(0).rgb; s.addAssign(smoothstep(0.004, 0.05, abs(c.r.sub(0.107)).add(abs(c.b.sub(0.098))))) } return s.div(8) }
export function groundMaterial(far = false) {
  const m = new THREE.MeshBasicNodeMaterial({ fog: false })
  const N = varying(attribute('nor', 'vec4').xyz), W = varying(attribute('wuv', 'vec4')), Bv = varying(attribute('bld', 'vec4').mul(255))
  m.colorNode = Fn(() => {
    const kind = round(Bv.x).toVar(), P = positionWorld, n = normalize(N).toVar(), xz = P.xz, col = vec3(0).toVar()
    const big = vnoise(xz.mul(0.045)).mul(0.6).add(vnoise(xz.mul(0.21)).mul(0.4)).toVar()
    const dist = length(T.cameraPosition.sub(P)).toVar()
    If(kind.equal(LAND).or(float(far ? 1 : 0).equal(1)), () => {
      if (WX.snow) { col.assign(shade({ n: snowNormal(n, xz, 0), ng: up, albedo: snowAlbedo(xz).mul(mix(0.55, 1, smoothstep(0.25, 0.5, vnoise(xz.mul(0.02))))), rough: 0.9 })); return }
      const g = vnoise(xz.mul(0.011)).mul(0.5).add(vnoise(xz.mul(0.05)).mul(0.5)), park = kind.equal(GRASS)
      const a = select(park, mix(vec3(0.11, 0.085, 0.025), vec3(0.17, 0.095, 0.03), g), mix(vec3(...(CITY.land[0] as [number, number, number])), vec3(...(CITY.land[1] as [number, number, number])), g))
      if (far) col.assign(shade({ n, albedo: a, rough: 0.9 }))
      else {        // open sand, combed by the wind and still damp in the hollows
        const w = xz.add(vec2(vnoise(xz.mul(0.13)), vnoise(xz.mul(0.13).add(37))).mul(5)), fade = smoothstep(130, 25, length(T.cameraPosition.sub(P))), rip = w.x.mul(5.2).add(w.y.mul(2.1)), damp = smoothstep(0.42, 0.66, vnoise(xz.mul(0.07).add(5)).mul(0.6).add(vnoise(xz.mul(0.4)).mul(0.4)))
        col.assign(shade({ n: normalize(vec3(rip.cos().mul(0.16).mul(fade).add(vnoise(xz.mul(0.5)).sub(0.5).mul(0.25)), 1, rip.cos().mul(0.07).mul(fade).add(vnoise(xz.mul(0.5).add(19)).sub(0.5).mul(0.25)))), ng: up, albedo: a.mul(vnoise(xz.mul(23)).mul(0.22).add(0.89)).mul(mix(1, 0.62, damp)), rough: mix(0.95, 0.6, damp) }))
      }
    }).ElseIf(kind.equal(STEEL), () => {                               // rails: rust on the sides, the top polished by wheels
      const V = viewDir(), top = step(0.5, n.y), F = float(0.55).add(float(0.45).mul(pow(float(1).sub(max(dot(n, V), 0.02)), 5))), r = V.negate().reflect(n)
      col.assign(shade({ n, albedo: mix(vec3(0.10, 0.055, 0.035), vec3(0.05), top), rough: 0.5 }).add(skyRadiance(vec3(r.x, max(r.y, 0.02), r.z), 3).min(12).mul(F).mul(0.55).mul(top)))
    }).ElseIf(kind.equal(BALLAST), () => {                             // crushed stone and sleepers
      const g = vnoise(xz.mul(9)).mul(0.5).add(vnoise(xz.mul(23)).mul(0.5)), oil = smoothstep(0.35, 0.7, vnoise(xz.mul(0.35))).mul(0.35), a = mix(vec3(0.085, 0.072, 0.062), vec3(0.20, 0.18, 0.165), g).mul(float(1).sub(oil)).mul(big.mul(0.5).add(0.75)), s = WX.snow ? smoothstep(0.30, 0.52, vnoise(xz.mul(1.1)).mul(0.6).add(vnoise(xz.mul(4)).mul(0.4))) : float(0)
      col.assign(shade({ n: normalize(vec3(vnoise(xz.mul(11)).sub(0.5).mul(0.7), 1, vnoise(xz.mul(11).add(9)).sub(0.5).mul(0.7))), ng: up, albedo: mix(a.mul(WX.wet ? 0.7 : 1), snowAlbedo(xz), s), rough: WX.wet ? 0.55 : 0.9 }))
    }).ElseIf(kind.equal(GRASS), () => {
      if (WX.snow) { col.assign(shade({ n: snowNormal(up, xz, grain(dist)), ng: up, albedo: mix(vec3(0.20, 0.19, 0.11), snowAlbedo(xz), DEEP ? float(1) : smoothstep(0.10, 0.24, vnoise(xz.mul(2.3)).mul(0.5).add(vnoise(xz.mul(0.2)).mul(0.5)))), rough: 0.9 })); return }
      const d = detail(xz.div(2.6), int(LAYER.grass)).div(4), d2 = detail(xz.div(9.1).add(0.3), int(LAYER.grass)).div(4), r = nrm(xz.div(2.6), int(LAYER.grass))
      const leaves = smoothstep(0.5, 0.75, vnoise(xz.mul(0.35)).mul(0.6).add(vnoise(xz.mul(3.1)).mul(0.4)))
      col.assign(shade({ n: normalize(vec3(r.x, 1, r.y.negate())), ng: up, albedo: mix(d.mul(0.6).add(d2.mul(0.5)), vec3(0.30, 0.15, 0.03).mul(d.y.mul(4).add(0.3)), leaves.mul(0.6 * LEAVES)).mul(WX.trees === 'summer' ? vec3(0.50, 1.05, 0.50) : WX.trees === 'bare' && CITY.leaves ? vec3(1.0, 0.92, 0.78) : vec3(1)), rough: 0.95 }))
    }).ElseIf(kind.equal(SIDE).or(kind.equal(CURB)), () => {
      // 5 ft concrete flags aligned with the grid
      const g = vec2(xz.x.mul(GRID[0]).add(xz.y.mul(GRID[1])), xz.y.mul(GRID[0]).sub(xz.x.mul(GRID[1]))).div(1.52), c = floor(g), e = abs(fract(g).sub(0.5)), fw = foot(g.x).add(foot(g.y))
      const joint = smoothstep(float(0.488).sub(fw), 0.496, max(e.x, e.y)).mul(clamp(float(0.05).div(fw), 0, 1)), r = nrm(xz.div(2.1), int(LAYER.concrete))
      const gum = smoothstep(0.80, 0.84, vnoise(xz.mul(5.5))).mul(0.25)
      const a = vec3(0.33, 0.31, 0.285).mul(hash12(c).mul(0.22).add(0.86)).mul(detail(xz.div(2.1), int(LAYER.concrete)).mul(0.55).add(0.45)).mul(big.mul(0.5).add(0.7)).mul(float(1).sub(joint.mul(0.55))).mul(float(1).sub(gum))
      const under = vec3(a).toVar()
      if (WX.snow) {      // trodden to grey where people walk, untouched along the walls
        const s = smoothstep(0.34, 0.56, vnoise(xz.mul(0.30)).mul(0.55).add(vnoise(xz.mul(1.9)).mul(0.45))).toVar(), top = step(0.5, n.y)
        if (DEEP) {       // packed hard and strewn with grit where people walk, dented by their boots, loose snow beside it
          const steps = vnoise(xz.mul(3.4)).mul(0.6).add(vnoise(xz.mul(7.9)).mul(0.4)), fine = grain(dist), grit = step(0.80, vnoise(xz.mul(38))).mul(fine).mul(float(1).sub(s)), packed = vec3(0.56, 0.565, 0.58).mul(steps.mul(0.30).add(0.82)).mul(mix(vec3(1), vec3(0.45, 0.38, 0.30), grit.mul(0.8)))
          const dent = vec3(vnoise(xz.mul(3.4).add(0.7)).sub(vnoise(xz.mul(3.4))), 0, vnoise(xz.mul(3.4).add(23)).sub(0.5)).mul(0.5)
          under.assign(mix(packed, snowAlbedo(xz), s).mul(0.55)); col.assign(shade({ n: normalize(mix(n, snowNormal(n, xz, fine).add(dent.mul(float(1).sub(s))), top)), ng: n, albedo: mix(vec3(0.62, 0.64, 0.68), mix(packed, snowAlbedo(xz), s), top), rough: 0.92 }))
        } else
        col.assign(shade({ n: normalize(mix(n, snowNormal(n, xz, grain(dist)), top)), ng: n, albedo: mix(a.mul(0.7), mix(vec3(0.40, 0.42, 0.45), snowAlbedo(xz), s), mix(0.35, mix(0.80, 1, s), top)), rough: 0.85 }))
      } else if (!WX.wet) col.assign(shade({ n: normalize(vec3(r.x.mul(0.35), 1, r.y.mul(-0.35)).mul(vec3(1, step(0.5, n.y), 1)).add(n)), ng: n, albedo: select(kind.equal(CURB), a.mul(0.75), a), rough: 0.88 }))
      const { pool, wet } = rain(xz.add(70), joint), nn = select(kind.equal(CURB), n, normalize(vec3(r.x.mul(mix(0.3, 0.03, pool)), 1, r.y.mul(mix(-0.3, -0.03, pool))))).toVar(), V = viewDir(), F = float(0.02).add(float(0.98).mul(pow(float(1).sub(max(dot(nn, V), 0.02)), 5)))
      if (WX.wet) col.assign(shade({ n: nn, ng: n, albedo: select(kind.equal(CURB), a.mul(0.75), a).mul(mix(0.62, 0.42, pool)), rough: mix(0.42, 0.10, pool) }))
      If(length(T.cameraPosition.sub(P)).lessThan(450), () => {          // shop windows light the pavement in front of them
        const j = ign(), spill = float(0).toVar()
        for (const [x, z] of [[GRID[0], GRID[1]], [-GRID[0], -GRID[1]], [-GRID[1], GRID[0]], [GRID[1], -GRID[0]]]) { const r = fract(j.add(x * 7.31)).mul(7).add(0.4), q = xz.add(vec2(x, z).mul(r)); spill.addAssign(step(4, heightAt(vec3(q.x, 0, q.y))).mul(step(0.2, hash12(floor(vec2(q.x.mul(GRID[0]).add(q.y.mul(GRID[1])), q.y.mul(GRID[0]).sub(q.x.mul(GRID[1]))).div(4.6))))).mul(exp(r.mul(-0.33)))) }
        col.addAssign(under.mul(vec3(1.0, 0.62, 0.32)).mul(spill).mul(1.5 * WX.glow))
      })
      if (WX.wet) If(F.greaterThan(uMirror), () => { col.addAssign(reflectCity(P.add(vec3(0, 0.6, 0)), V.negate().reflect(nn), ign(), float(1)).mul(F).mul(mix(0.3, 1, pool))) })
      if (WX.wet) col.assign(withMirror(col, nn, pool, V))
    }).Else(() => {
      const u = xz.div(3.4), d = detail(u, int(LAYER.asphalt)), r = nrm(u, int(LAYER.asphalt)), paint = kind.equal(PAINT).or(kind.equal(YELLOW))
      const patch = step(0.62, vnoise(floor(vec2(xz.x.mul(GRID[0]).add(xz.y.mul(GRID[1])), xz.y.mul(GRID[0]).sub(xz.x.mul(GRID[1]))).div(vec2(3.1, 7.3))).mul(1.31)))
      const wear = smoothstep(0.25, 0.62, vnoise(xz.mul(1.7)).mul(0.5).add(d.x.mul(0.45)))
      const asphalt = vec3(0.062, 0.061, 0.062).mul(d.mul(0.8).add(0.2)).mul(big.mul(0.9).add(0.55)).mul(select(patch, 0.68, 1))
      const pc = select(kind.equal(YELLOW), vec3(0.62, 0.36, 0.05), vec3(0.66, 0.64, 0.60)), a = select(paint, mix(asphalt, pc, wear.mul(0.85)), asphalt)
      if (!WX.wet && !WX.snow) { col.assign(shade({ n: normalize(vec3(r.x.mul(0.5), 1, r.y.mul(-0.5))), ng: up, albedo: a.mul(1.25), rough: 0.72 })); return }
      if (WX.snow) {      // hard frost: dry asphalt bleached by road salt, packed snow between the wheel tracks and ploughed snow along the kerb. Nothing here is wet, so nothing shines
        const k = kerb(P).toVar(), salt = smoothstep(0.30, 0.70, vnoise(xz.mul(0.55)).mul(0.55).add(vnoise(xz.mul(3.7)).mul(0.45))), dust = smoothstep(0.42, 0.74, vnoise(xz.mul(0.27)).mul(0.55).add(vnoise(xz.mul(1.6)).mul(0.30)).add(vnoise(xz.mul(9)).mul(0.15)).add(DEEP ? 0.30 : 0)).mul(DEEP ? 0.80 : 0.62)
        const slush = clamp(smoothstep(0.10, 0.42, k.add(vnoise(xz.mul(0.9)).sub(0.5).mul(0.22))).add(dust), 0, 1).toVar()
        const dry = mix(a.mul(1.25), vec3(0.235, 0.24, 0.25).mul(d.x.mul(0.5).add(0.6)), salt.mul(0.38).add(0.14))
        col.assign(shade({ n: normalize(mix(normalize(vec3(r.x.mul(0.5), 1, r.y.mul(-0.5))), snowNormal(up, xz, grain(dist)), slush)), ng: up, albedo: mix(dry, mix(vec3(...(DEEP ? [0.36, 0.355, 0.35] : [0.42, 0.435, 0.46]) as [number, number, number]), snowAlbedo(xz), smoothstep(DEEP ? 0.80 : 0.40, DEEP ? 1.05 : 0.95, slush)), slush), rough: 0.92 })); return
      }
      // it rained a moment ago: low sun plus wet asphalt is half the picture
      const { pool, wet } = rain(xz, float(1).sub(d.x))
      const nn = normalize(vec3(r.x.mul(mix(0.22, 0.025, pool)), 1, r.y.mul(mix(-0.22, -0.025, pool)))), V = viewDir(), nv = max(dot(nn, V), 0.02), F = float(0.02).add(float(0.98).mul(pow(float(1).sub(nv), 5)))
      col.assign(shade({ n: nn, ng: up, albedo: a.mul(mix(0.60, 0.42, pool)), rough: mix(0.34, 0.09, pool) }))
      If(F.greaterThan(uMirror), () => { col.addAssign(reflectCity(P.add(vec3(0, 0.6, 0)), V.negate().reflect(nn), ign(), float(1)).mul(F).mul(wet)) })
      col.assign(withMirror(col, nn, pool, V))
    })
    return min(col, vec3(600))
  })()
  return m
}

/** Distance to the nearest crack between Voronoi cells: ice breaks into straight-edged plates. */
const floes = wgslFn(`fn floes(q: vec2f) -> f32 {
  let c = floor(q); let f = q - c; var a = 9.0; var b = 9.0; var pa = vec2f(0.0); var pb = vec2f(0.0);
  for (var y = -1; y < 2; y++) { for (var x = -1; x < 2; x++) {
    let o = vec2f(f32(x), f32(y)); let i = c + o; let h = fract(sin(vec2f(dot(i, vec2f(127.1, 311.7)), dot(i, vec2f(269.5, 183.3)))) * 43758.5453); let r = o + 0.1 + 0.8 * h - f; let d = dot(r, r);
    if (d < a) { b = a; pb = pa; a = d; pa = r; } else if (d < b) { b = d; pb = r; }
  } }
  return dot(0.5 * (pa + pb), normalize(pb - pa));
}`)

export function waterMaterial() {
  const m = new THREE.MeshBasicNodeMaterial({ fog: false })
  m.colorNode = Fn(() => {
    const P = positionWorld, p = P.xz, V = viewDir().toVar(), dist = T.cameraPosition.sub(P).length(), t = uTime
    const wave = (d: any, len: number, sp: number) => { const k = 6.283 / len, ph = dot(p, d).mul(k).add(t.mul(sp)).add(vnoise(p.div(len * 2.3)).mul(9)); return d.mul(ph.cos()) }
    // a wave shorter than a few pixels would shimmer in stripes, so it fades out and its slope goes into the roughness instead
    const px = max(dFdx(p).length(), dFdy(p).length()).toVar(), fade = (len: number) => float(1).sub(smoothstep(len * 0.10, len * 0.34, px))
    const W: [number, number, number, number, number][] = [[1, 0.5, 17, 1.6, 0.017], [0.55, -0.8, 11.3, 1.9, 0.021], [0.7, -0.6, 7.3, 2.3, 0.036], [0.2, 1, 4.7, 3.0, 0.036], [1, 0.1, 2.9, 3.9, 0.045], [0.4, 1, 1.3, 5.7, 0.05]]
    const g = vec2(0).toVar(), lost = float(0).toVar(), gust = vnoise(p.mul(0.011).add(t.mul(0.05))).mul(0.9).add(0.55)
    for (const [x, y, len, sp, a] of W) { const f = fade(len).toVar(); g.addAssign(wave(normalize(vec2(x, y)), len, sp).mul(f.mul(gust).mul(a))); lost.addAssign(float(1).sub(f).mul(a * a)) }
    const n = normalize(vec3(g.x, 1, g.y)).toVar(), R = V.negate().reflect(n).toVar(), nv = max(dot(n, V), 0.01)
    // unresolved chop becomes roughness, which stretches the sun into a glitter path
    const rough = lost.mul(gust).mul(9).add(0.01).sqrt().add(vnoise(p.mul(0.004).add(t.mul(0.01))).mul(0.05)), F = float(0.02).add(float(0.98).mul(pow(float(1).sub(nv), 5).mul(float(1).sub(rough.mul(1.4)))))
    const refl = skyRadiance(normalize(vec3(R.x, max(R.y, 0.02).add(rough.mul(0.25)), R.z)), rough.mul(20).add(2))
    // light above the open sea beyond the map: that of clear air at its edge
    const E = MAP / 2 - 60, off = smoothstep(E - 420, E, max(abs(P.x), abs(P.z))), at = vec3(clamp(P.x, -E, E), mix(P.y, 170, off), clamp(P.z, -E, E)), body = vec3(0.012, 0.022, 0.022).mul(irradiance(at, up).mul(2.5))
    const spec = sunColor.mul(ggx(n, V, sunDir, rough, vec3(0.02))).mul(sunDir.y).mul(1)
    const sea = min(refl.mul(F).add(body).add(spec), vec3(400)).toVar()
    if (WX.snow && 'ice' in CITY) {       // the harbour in January: snowy floes, dark leads between them, slush along the edges
      const q = p.add(vec2(vnoise(p.mul(0.16)), vnoise(p.mul(0.16).add(31))).mul(3.2)), big = floes(q.div(46)).mul(46).toVar(), small = floes(q.div(13).add(7)).mul(13).toVar(), soft = px.mul(0.5).add(0.12)
      const open = vnoise(p.mul(0.0047).add(5)).mul(0.75).add(vnoise(p.mul(0.019)).mul(0.25)), broken = smoothstep(0.36, 0.60, open), drift = smoothstep(0.55, 0.80, open).mul(7)
      const ice = smoothstep(0, soft, big.sub(drift.mul(1.6).add(0.5))).mul(mix(1, smoothstep(0, soft, small.sub(drift.add(0.25))), broken)).toVar(), bare = smoothstep(0.45, 0.75, vnoise(q.mul(0.028).add(50)))
      If(ice.greaterThan(0.003), () => { sea.assign(mix(sea, shade({ n: snowNormal(up, p, grain(dist)), ng: up, albedo: mix(snowAlbedo(p).mul(0.86), vec3(0.30, 0.36, 0.40), bare.mul(0.75)), rough: 0.7 }), ice)) })
    }
    return sea
  })()
  return m
}
