import * as THREE from 'three/webgpu'
import { T } from './tsl'
import { foot, sunColor, sunDir, tangentOf, up, uTime, uMirror } from './env'
import { hash12, hash22, vnoise, ign } from './noise'
import { detail, nrm, LAYER } from './textures'
import { shade, sunAt, viewDir, ggx } from './shading'
import { reflectCity, giSample, giEval } from './gi'
import { skyRadiance } from './sky'
import { withMirror } from './mirror'
import { CITY, GRID } from './city'
import { LAKE, ledWall } from './event'
import { WX, DEEP, LAMP } from './weather'
import { GAIN, ROOMS, roomAt } from './rooms'
import { snowAlbedo, snowNormal, snowCover, grain } from './snow'
const { Fn, vec2, vec3, float, int, attribute, varying, positionWorld, If, floor, fract, fwidth, max, min, abs, clamp, mix, select, step, smoothstep, dot, normalize, round, pow, exp, length } = T

const [BRICK, STONE, GLASS, MODERN, ESB] = [0, 1, 2, 3, 4]
/** Box-filtered window: coverage of [-w, w] under a pixel footprint f. Keeps thousands of windows alias-free. */
const cover = (x: any, w: any, f: any) => clamp(w.sub(abs(x)).div(f).add(0.5), 0, 1).mul(min(float(1), w.mul(2).div(f)))

/** Somebody comes home, somebody goes to bed: each window draws a new lot every 25 minutes or so, each at its own moment. With thousands in view, one changes every second or two. */
const awake = (h: any, period: number) => fract(h.x.add(floor(uTime.div(period).add(fract(h.x.mul(57.3).add(h.y.mul(31.7))))).mul(0.618034)))
/** The light of a television: held for a scene, cut to the next, never quite still. x brightness, y how warm the picture is. */
const telly = (seed: any) => {
  const t = uTime.add(seed.mul(700)), cut = floor(t.mul(0.31)).add(floor(t.mul(0.83).add(seed.mul(9)))).add(floor(t.mul(0.117))), a = hash22(vec2(cut, seed.mul(311)))
  return vec2(a.x.mul(a.x).mul(1.25).add(0.22).mul(hash12(vec2(floor(t.mul(9)), seed.mul(97))).mul(0.16).add(0.92)), a.y)
}

export function buildingMaterial(far = false) {
  const m = new THREE.MeshBasicNodeMaterial({ fog: false })
  const N = varying(attribute('nor', 'vec4').xyz), W = varying(attribute('wuv', 'vec4')), Bv = varying(attribute('bld', 'vec4').mul(255)), C = varying(attribute('col', 'vec4'))
  m.colorNode = Fn(() => {
    const n = normalize(N).toVar(), P = positionWorld, style = round(Bv.x).toVar(), s1 = round(Bv.y).div(255).toVar(), s2 = round(Bv.z).div(255).toVar(), kind = round(Bv.w).toVar()
    const base = pow(C.rgb, vec3(2.2)).toVar(), minH = C.a.mul(255), seed = s1.mul(97).add(s2.mul(531)).toVar()
    const V = viewDir().toVar(), Tn = tangentOf(n).toVar(), dist = T.cameraPosition.sub(P).length().toVar()
    const col = vec3(0).toVar(), isWall = kind.equal(0).and(abs(n.y).lessThan(0.5))
    const party = kind.equal(2), brick = style.equal(BRICK).or(party).toVar(), ashlar = style.equal(STONE).or(style.equal(ESB)).and(party.not()).and((CITY as { plaster?: number }).plaster ? s1.lessThan(0.1) : true).toVar(), matLayer = select(brick, LAYER.brick, LAYER.concrete).toVar()

    // ---- surface detail shared by walls and trim
    const flatTop = abs(n.y).greaterThan(0.5), wuv = select(flatTop, P.xz, vec2(W.x, W.y)).toVar()
    const texScale = select(brick, 1.25, 4.3), tuv = wuv.div(texScale).toVar()
    const d0 = detail(tuv, int(matLayer)).mul(0.5).add(detail(select(brick, tuv, tuv.yx.mul(0.317).add(0.21)), int(matLayer)).mul(0.5)), nr = nrm(tuv, int(matLayer)).toVar()
    const grime = vnoise(wuv.mul(vec2(0.55, 0.045)).add(seed)).mul(0.6).add(vnoise(wuv.mul(0.09).add(seed.mul(1.7))).mul(0.4)).toVar()
    const wallCol = base.mul(mix(vec3(1), d0, select(brick, 0.85, 0.28))).mul(mix(0.72, 1.12, grime)).toVar()
    // limestone is laid in coursed blocks with fine joints and slight tonal shifts from block to block
    const course = wuv.y.div(0.62), blk = vec2(wuv.x.div(1.25).add(floor(course).mul(0.5)), course), bf = abs(fract(blk).sub(0.5)), jf = foot(wuv.y).add(foot(wuv.x)).add(0.001)
    const jointA = max(smoothstep(float(0.488).sub(jf.mul(0.4)), 0.496, bf.x), smoothstep(float(0.476).sub(jf.mul(0.8)), 0.49, bf.y)).mul(clamp(float(0.035).div(jf), 0, 1))
    wallCol.mulAssign(select(ashlar.and(flatTop.not()), mix(1, hash12(floor(blk).add(seed)).mul(0.16).add(0.92), clamp(float(0.4).div(jf), 0, 1)).mul(float(1).sub(jointA.mul(0.38))), 1))
    // soot collects under ledges near the top, splash-back at the street
    wallCol.mulAssign(mix(0.82, 1, smoothstep(0, 5, W.w.sub(W.y))).mul(mix(0.8, 1, smoothstep(0, 3, W.y))))
    const bump = select(flatTop, n, normalize(n.add(Tn.mul(nr.x).add(up.mul(nr.y)).mul(select(brick, 0.55, 0.16))))).toVar()

    If(kind.equal(1), () => {                                          // ---- roofs
      const ru = P.xz.div(4.5), light = step(0.62, s2), tar = mix(vec3(...(CITY.roofs[0] as [number, number, number])), vec3(...(CITY.roofs[1] as [number, number, number])), light), rn = nrm(ru, int(LAYER.roof))
      const seams = float(1).sub(cover(fract(P.x.mul(GRID[0]).add(P.z.mul(GRID[1])).div(3)).sub(0.5).mul(3), float(1.46), foot(P.x).add(0.02))).mul(0.25)
      const stains = vnoise(P.xz.mul(0.16)).mul(0.55).add(vnoise(P.xz.mul(0.7)).mul(0.3)).add(0.5)
      const a = tar.mul(detail(ru, int(LAYER.roof)).mul(0.5).add(0.5)).mul(stains).mul(float(1).sub(seams))
      if (WX.snow) { col.assign(shade({ n: snowNormal(n, P.xz, grain(dist)), ng: n, albedo: mix(a, snowAlbedo(P.xz), smoothstep(DEEP ? -0.3 : 0.05, DEEP ? -0.1 : 0.22, vnoise(P.xz.mul(0.21)).mul(0.7).add(vnoise(P.xz.mul(1.1)).mul(0.3)))), rough: 0.9 })); return }
      if (!WX.wet) { col.assign(shade({ n: normalize(n.add(vec3(rn.x, 0, rn.y.negate()).mul(0.3))), ng: n, albedo: a.mul(0.9), rough: 0.85 })); return }
      // A film of rain covers the whole roof and mirrors the city. Where it stands deeper it lies flatter, so the mirror sharpens; there is no edge to see.
      const deep = smoothstep(0.30, 0.78, vnoise(P.xz.mul(0.055).add(40)).mul(0.7).add(vnoise(P.xz.mul(0.24)).mul(0.3))).toVar(), Vr = viewDir().toVar(), dv = T.cameraPosition.sub(P).length().toVar()
      const breeze = vec2(vnoise(P.xz.mul(1.9).add(uTime.mul(0.9))), vnoise(P.zx.mul(1.9).sub(uTime.mul(0.8)))).sub(0.5).mul(0.035).mul(smoothstep(260, 40, dv))
      const rnn = normalize(n.add(vec3(rn.x, 0, rn.y.negate()).mul(mix(0.085, 0.008, deep)).mul(smoothstep(900, 60, dv).mul(0.8).add(0.2))).add(vec3(breeze.x, 0, breeze.y))).toVar()
      const Fr = float(0.035).add(float(0.965).mul(pow(float(1).sub(max(dot(rnn, Vr), 0.02)), 4))).toVar(), Rr = Vr.negate().reflect(rnn).toVar(), mirror = vec3(0).toVar()
      Rr.y.assign(max(Rr.y, 0.01))
      If(dv.lessThan(900).and(Fr.greaterThan(uMirror)), () => { mirror.assign(reflectCity(P.add(vec3(0, 1.2, 0)), Rr, ign(), float(0.5))) }).Else(() => { mirror.assign(skyRadiance(Rr, 3)) })
      col.assign(shade({ n: rnn, ng: n, albedo: a.mul(mix(0.46, 0.34, deep)), rough: mix(0.24, 0.085, deep), spec: vec3(0) }).add(mirror.min(12).mul(Fr).mul(mix(0.72, 1, deep))))
      col.assign(withMirror(col, rnn, deep, Vr))
    }).ElseIf(kind.equal(4), () => {                                   // ---- painted sheet metal with standing seams running up the slope; W.x is measured along the eaves
      const pitch = 0.58, sx = abs(fract(W.x.div(pitch)).sub(0.5)).mul(pitch), fw = foot(W.x), rib = cover(float(pitch / 2).sub(sx), float(0.018), fw.add(0.002)), sheet = hash12(vec2(floor(W.x.div(pitch)), floor(W.y.div(1.1))).add(seed))
      const worn = vnoise(vec2(W.x.mul(0.9), W.y.mul(0.22)).add(seed)), a = base.mul(mix(1, sheet.mul(0.16).add(0.92), clamp(float(0.5).div(fw.add(0.01)), 0, 1))).mul(worn.mul(0.35).add(0.80)).mul(float(1).sub(rib.mul(0.35))).toVar()
      if (WX.snow) { const lies = smoothstep(DEEP ? 0.14 : 0.30, DEEP ? 0.30 : 0.42, vnoise(P.xz.mul(0.33)).mul(0.6).add(vnoise(P.xz.mul(1.6)).mul(0.25)).add(0.22)); col.assign(shade({ n: normalize(mix(n, snowNormal(n, P.xz, grain(dist)), lies)), ng: n, albedo: mix(a, snowAlbedo(P.xz), lies), rough: mix(0.55, 0.9, lies) })); return }
      const ripple = nrm(vec2(W.x, W.y).div(3.1), int(LAYER.roof)), rn = normalize(n.add(vec3(ripple.x, 0, ripple.y).mul(0.05))).toVar(), rough = WX.wet ? 0.20 : 0.42, Vr = viewDir().toVar(), Fr = float(WX.wet ? 0.05 : 0.04).add(pow(float(1).sub(max(dot(rn, Vr), 0.02)), 4.5).mul(WX.wet ? 0.8 : 0.35)).toVar()
      const Rr = Vr.negate().reflect(rn).toVar(); Rr.y.assign(max(Rr.y, 0.02))
      col.assign(shade({ n: rn, ng: n, albedo: a.mul(WX.wet ? 0.7 : 1), rough, spec: vec3(0) }).add(skyRadiance(Rr, WX.wet ? 2 : 5).min(12).mul(Fr)))
    }).ElseIf(isWall, () => {                                          // ---- windows
      const top = W.w, tot = W.z, G = style.equal(GLASS), E = style.equal(ESB), M = style.equal(MODERN)
      const deco = style.equal(STONE).and(s1.greaterThan(0.55)).or(E)
      const fh0 = select(E, 3.65, select(G, 3.9, s2.mul(0.9).add(3.15))), shopH = select(minH.lessThan(1), float(4.9), float(0)), y0 = max(shopH, minH)
      const nf = max(round(top.sub(y0).sub(select(G, 0.4, 1.7)).div(fh0)), 1), fh = top.sub(y0).sub(select(G, 0.4, 1.7)).div(nf).toVar(), fy = W.y.sub(y0).div(fh).toVar()
      const bw0 = select(G, s1.mul(0.7).add(1.45), select(E, 2.75, select(M, s1.mul(3).add(2.6), s1.mul(1.3).add(2.15)))), nb = max(floor(tot.div(bw0)), 1), bw = tot.div(nb).toVar(), fx = W.x.div(bw).toVar()
      const cell = vec2(floor(fx), floor(fy)).toVar(), l = vec2(fract(fx).sub(0.5).mul(bw), fract(fy).sub(0.5).mul(fh)).toVar()
      const shop = W.y.lessThan(4.9).and(minH.lessThan(1)).toVar()
      const hw = vec2(select(G, bw.mul(0.5).sub(0.045), select(M, bw.mul(0.5).sub(0.12), select(E, 0.72, bw.mul(s2.mul(0.1).add(0.24))))), select(G, fh.mul(0.5).sub(0.42), select(M, 0.86, select(E, 0.95, fh.mul(s1.mul(0.05).add(0.27)))))).toVar()
      const inRange = fy.greaterThan(0).and(fy.lessThan(nf)).and(tot.greaterThan(1.9))
      // shopfronts reuse the machinery with a coarser grid
      const sb = tot.div(max(floor(tot.div(s1.mul(2).add(3.6))), 1)), sx = W.x.div(sb)
      If(shop, () => { cell.assign(vec2(floor(sx).add(400), -3)); l.assign(vec2(fract(sx).sub(0.5).mul(sb), W.y.sub(1.95))); hw.assign(vec2(sb.mul(0.5).sub(0.28), 1.45)) })
      const f = max(foot(W.xy), vec2(0.003)).toVar(), px = max(fwidth(W.x), fwidth(W.y)).max(0.004).toVar()
      const valid = select(shop, tot.greaterThan(4), inRange)
      const hole = select(valid, cover(l.x, hw.x, f.x).mul(cover(l.y, hw.y, f.y)), 0).toVar()

      // ---- wall between the windows
      const pier = float(0).toVar()
      If(deco.and(shop.not()), () => {                               // art deco: spandrels recessed between limestone piers
        const sp = select(valid, cover(l.x, hw.x, f.x), 0); pier.assign(sp)
        const metal = mix(vec3(0.12, 0.115, 0.105), base.mul(0.5), select(E, 0, 0.6)), flute = abs(fract(l.x.mul(4)).sub(0.5)).mul(0.5).add(0.72)
        wallCol.assign(mix(wallCol, metal.mul(mix(1, flute, smoothstep(0.3, 0.05, f.x))), sp))
      })
      If(G, () => { wallCol.assign(mix(base.mul(1.5).add(0.02), vec3(0.40, 0.41, 0.42), step(bw.mul(0.5).sub(0.07), abs(l.x)))) })
      const sill = select(style.lessThan(2), cover(l.y.add(hw.y).add(0.09), float(0.09), f.y).mul(cover(l.x, hw.x.add(0.14), f.x)), 0)
      wallCol.assign(mix(wallCol, vec3(0.42, 0.39, 0.34), sill.mul(0.8)))
      if (WX.snow) {      // a line of snow on every sill, and what has not slid off the steep zinc
        const ledge = select(style.lessThan(2), cover(l.y.add(hw.y).add(DEEP ? -0.02 : 0.03), float(DEEP ? 0.09 : 0.035), f.y).mul(cover(l.x, hw.x.add(0.10), f.x)), 0).mul(smoothstep(0.1, 0.35, vnoise(vec2(W.x.mul(1.7), cell.y.add(seed)))))
        wallCol.assign(mix(wallCol, vec3(0.80, 0.84, 0.90), max(ledge, smoothstep(0.12, 0.3, n.y).mul(smoothstep(0.38, 0.55, vnoise(W.xy.mul(vec2(0.7, 0.35)).add(seed)))))))
      }
      const lintel = select(style.lessThan(2).and(s1.greaterThan(0.35)), cover(l.y.sub(hw.y).sub(0.13), float(0.13), f.y).mul(cover(l.x, hw.x.add(0.16), f.x)), 0)
      wallCol.assign(mix(wallCol, vec3(0.40, 0.36, 0.31), lintel.mul(0.7)))
      const streak = smoothstep(1.4, 0, l.y.add(hw.y).negate()).mul(step(l.y.add(hw.y), 0)).mul(cover(l.x, hw.x, f.x)).mul(vnoise(vec2(W.x.mul(7), cell.y)))
      wallCol.mulAssign(float(1).sub(streak.mul(0.28)))
      If(shop, () => {
        const band = cover(W.y.sub(3.95), float(0.42), f.y), h = hash22(vec2(floor(sx), seed)), hue = select(h.x.lessThan(0.3), vec3(0.06, 0.09, 0.07), select(h.x.lessThan(0.5), vec3(0.25, 0.03, 0.03), select(h.x.lessThan(0.7), vec3(0.03, 0.05, 0.12), vec3(0.05))))
        wallCol.assign(mix(wallCol.mul(0.8), hue, band.mul(step(0.25, h.y))))
      })
      const sunGeo = sunAt(P, n).toVar(), gi = giSample(P.add(n.mul(6)))      // shared by the wall and what is behind the glass
      const wallLit = shade({ n: bump, ng: n, albedo: wallCol, rough: select(G, 0.35, nr.z.mul(0.3).add(0.6)), sun: sunGeo, gi, ao: float(1).sub(pier.mul(0.25)) }).toVar()
      col.assign(wallLit)

      // ---- the opening itself
      If(hole.greaterThan(0.002), () => {
        const depth = select(G, 0.06, select(M, 0.16, select(shop, 0.35, 0.24))), vz = max(dot(V, n), 0.06), vt = vec2(dot(V, Tn), V.y).div(vz), nearW = smoothstep(0.35, 0.08, px).toVar()
        const q = l.sub(vt.mul(depth).mul(nearW)).toVar()                                   // parallax onto the recessed pane
        const inside = cover(q.x, hw.x, f.x.mul(0.7).add(0.004)).mul(cover(q.y, hw.y, f.y.mul(0.7).add(0.004))).toVar()
        const lz = max(dot(sunDir, n), 0.02), st = q.add(vec2(dot(sunDir, Tn), sunDir.y).div(lz).mul(depth)), rim = smoothstep(0, 0.05, hw.x.sub(abs(st.x))).mul(smoothstep(0, 0.05, hw.y.sub(abs(st.y))))
        const sunIn = sunGeo.mul(mix(0.75, rim, nearW)).mul(step(0, dot(sunDir, n))).toVar()
        const h = hash22(cell.add(seed)).toVar(), h2 = hash22(cell.mul(1.7).add(seed.mul(3.1)).add(9)).toVar()
        // frame and sash
        const fr = select(G, 0.03, select(shop, 0.07, 0.055)), sash = select(G.or(M).or(shop), 0, cover(q.y, float(0.035), f.y)), mid = select(M.or(E.not().and(s2.greaterThan(0.6)).and(G.not())), cover(q.x, float(0.03), f.x), 0)
        const pane = cover(q.x, hw.x.sub(fr), f.x).mul(cover(q.y, hw.y.sub(fr), f.y)).mul(float(1).sub(sash)).mul(float(1).sub(mid)).toVar()
        const frameCol = select(E, vec3(0.16, 0.05, 0.035), select(s2.lessThan(0.45), vec3(0.035), select(s2.lessThan(0.7), vec3(0.42, 0.40, 0.36), vec3(0.11, 0.085, 0.06))))
        const amb = giEval(gi, n, 0.667).toVar()
        const diffuse = sunColor.mul(sunIn).mul(dot(sunDir, n).max(0)).div(3.14159).add(amb.mul(0.8))
        const reveal = mix(wallCol, frameCol, inside)
        // glass: every pane sits at a slightly different angle, so reflections break up like the real thing
        const wob = h.sub(0.5).mul(select(G, 0.010, 0.022)).mul(smoothstep(0.9, 0.2, px).mul(0.8).add(0.2)).add(vec2(vnoise(q.mul(1.3).add(h.mul(50))), vnoise(q.mul(1.3).add(h2.mul(50)))).sub(0.5).mul(select(G, 0.004, 0.014)).mul(nearW))
        const gn = normalize(n.add(Tn.mul(wob.x)).add(up.mul(wob.y))).toVar(), R = V.negate().reflect(gn).toVar(), nv = clamp(dot(gn, V), 0.02, 1)
        const f0 = select(G, mix(vec3(0.24), base.mul(2.6).add(0.10), 0.6), vec3(0.075)), F = f0.add(float(1).sub(f0).mul(pow(float(1).sub(nv), 5))).toVar()
        // a window a few pixels wide shows the sky; only larger panes, and glass towers, are worth the search for what stands opposite
        const refl = reflectCity(P.add(n.mul(1.5)), R, ign(), far ? float(0) : select(px.lessThan(0.3).or(G.and(dist.lessThan(1400))), 0.5, 0)).toVar()
        const glint = sunColor.mul(sunIn).mul(ggx(gn, V, sunDir, float(0.09), f0)).mul(dot(gn, sunDir).max(0)).min(vec3(60, 38, 18))
        // rooms behind the glass, by interior mapping
        const room = vec3(0.02).toVar(), office = hash12(vec2(cell.y.mul(1.31), seed.add(3))), lit = step(select(shop, 0.14, select(G, mix(WX.office[0], WX.office[1], office.mul(office)), WX.home)), select(shop, h.x, select(G, awake(h, 3100), awake(h, 1500)))), tv = step(0.90, h2.x).mul(select(G.or(shop), 0, 1))
        // whole office floors work late under neutral light; homes are warm, and here and there a television flickers
        const show = telly(h2.y), warm = mix(mix(vec3(1.0, 0.54, 0.22), vec3(1.0, 0.80, 0.58), select(G, office.mul(0.5).add(0.6), h2.x)).mul(vec3(...LAMP)), mix(vec3(0.30, 0.52, 1.0), vec3(0.72, 0.62, 0.78), show.y).mul(show.x), tv).toVar()
        const power = select(shop, h.y.mul(1.2).add(1.9), select(G, h.y.mul(0.5).add(0.9), mix(mix(0.45, 2.3, h.y.mul(h.y)), 1.25, tv))), blind = select(shop, 0, step(0.35, h2.y).mul(h2.x.mul(0.75)))
        If(shop.and(dist.lessThan(far ? 0 : 420)), () => {      // shops share the pictures of scripts/rooms.py
          const wide = hw.x.div(3), tall = hw.y.div(1.65); room.assign(roomAt(vec2(q.x.div(wide), q.y.div(tall)).clamp(vec2(-2.99, -1.64), vec2(2.99, 1.64)), vt.negate().div(vec2(wide, tall)), floor(h2.x.mul(ROOMS * 2 - 0.01)), select(h2.y.greaterThan(0.5), 1, -1), px.div(wide)).mul(GAIN).mul(vec3(...LAMP)).mul(lit.mul(0.95).add(0.05)))
        }).ElseIf(px.lessThan(0.22).and(dist.lessThan(far ? 0 : 420)), () => {
          const dep = select(shop, 6, 4.2), hx = bw.mul(select(G, 1.5, 0.75)).max(1.6), hy = select(shop, 1.75, fh.mul(0.46)), rd = vec3(vt.negate(), -1), ro = vec3(q, 0)
          const sgx = select(rd.x.lessThan(0), -1, 1), sgy = select(rd.y.lessThan(0), -1, 1)
          const tx = hx.sub(ro.x.mul(sgx)).max(0.05).div(abs(rd.x).max(1e-3)), ty = hy.sub(ro.y.mul(sgy)).max(0.05).div(abs(rd.y).max(1e-3)), t = min(min(tx, ty), dep).toVar(), hp = ro.add(rd.mul(t)).toVar()
          const wallH = hash22(cell.add(seed.mul(2)).add(31)), wc = mix(vec3(0.42, 0.36, 0.29), vec3(0.62, 0.58, 0.52), wallH.x), isCeil = ty.lessThan(min(tx, dep)), isBack = dep.lessThan(min(tx, ty))
          const furn = isBack.and(hp.y.lessThan(hy.negate().add(hash12(floor(vec2(hp.x.mul(1.4), 0)).add(cell).add(seed)).mul(1.7)))), pic = isBack.and(abs(hp.x.sub(wallH.y.sub(0.5))).lessThan(0.5)).and(abs(hp.y.sub(0.2)).lessThan(0.35))
          const lampv = isCeil.and(rd.y.greaterThan(0)).and(abs(fract(hp.x.mul(0.6)).sub(0.5)).lessThan(0.14)).and(abs(fract(hp.z.mul(0.5)).sub(0.5)).lessThan(0.28))
          const surf = select(isCeil, select(rd.y.greaterThan(0), vec3(0.62), vec3(0.13, 0.085, 0.055)), select(furn, vec3(0.09, 0.065, 0.05), select(pic, vec3(0.18, 0.12, 0.10), wc))).toVar()
          const ld = length(hp.sub(vec3(0, hy.mul(0.7), dep.mul(-0.5)))), day = amb.mul(exp(hp.z.mul(0.5))).mul(0.5)
          room.assign(surf.mul(lit.mul(power).mul(warm).mul(float(2.6).div(ld.mul(ld).mul(0.35).add(1))).add(day)).add(select(lampv, warm.mul(lit).mul(power).mul(5), 0)))
        }).Else(() => { room.assign(warm.mul(lit).mul(power).mul(0.46).add(amb.mul(select(G, 0.16, 0.07)))) })
        const blindMask = step(hw.y.sub(hw.y.mul(2).mul(blind)), q.y), slat = mix(1, abs(fract(q.y.mul(18)).sub(0.5)).add(0.62), smoothstep(0.03, 0.008, f.y))
        room.assign(mix(room, vec3(0.52, 0.47, 0.38).mul(slat).mul(diffuse.mul(0.55).add(warm.mul(lit).mul(power).mul(0.34))), blindMask))
        const tint = select(G, base.mul(1.3).add(0.12), vec3(0.86, 0.90, 0.88))
        const dirt = vnoise(q.mul(2.2).add(h.mul(9))).mul(0.05)
        const glass = room.mul(tint).mul(float(1).sub(F)).add(refl.mul(F)).add(glint).add(diffuse.mul(dirt).mul(0.4))
        const frameLit = reveal.mul(diffuse.add(warm.mul(lit).mul(power).mul(0.22)))      // the room spills onto its own reveals
        const opening = mix(frameLit, glass, pane.mul(inside))
        col.assign(mix(col, opening, hole))
      })
      // Window light in the mist: walk back along the line of sight through the few metres of air in front of the wall and gather what each lit window throws into it.
      if (!far) If(dist.lessThan(420), () => {
        const vz = max(dot(V, n), 0.035).toVar(), vt = vec2(dot(V, Tn), V.y).div(vz).toVar(), REACH = 5.5, N = select(dist.lessThan(90), int(7), int(4)).toVar(), Nf = float(N).toVar(), sEnd = min(float(REACH), dist.mul(vz).mul(0.9)).toVar(), j = ign().toVar(), glow = vec3(0).toVar()
        const low = P.y.lessThan(7.5).and(minH.lessThan(1)).toVar()
        T.Loop({ start: int(0), end: N, type: 'int', condition: '<' }, ({ i }: any) => {
          const f = float(i).add(j).div(Nf), s = f.mul(f).mul(sEnd).toVar(), ds = f.mul(2).div(Nf).mul(sEnd), w = W.xy.add(vt.mul(s)).add(vec2(0, s.mul(0.28))).toVar()      // beams sink a little: rooms are lit from the ceiling
          const sh = w.y.lessThan(4.9).and(low).toVar(), gx = w.x.div(select(sh, sb, bw)), gy = w.y.sub(y0).div(fh), c = vec2(floor(gx).add(select(sh, 400, 0)), select(sh, -3, floor(gy))).toVar()
          const size = vec2(select(sh, sb, bw), select(sh, 4.9, fh)).toVar(), q = vec2(fract(gx).sub(0.5).mul(size.x), select(sh, w.y.sub(1.95), fract(gy).sub(0.5).mul(fh))), half = select(sh, vec2(sb.mul(0.5).sub(0.28), 1.45), min(vec2(select(G, bw.mul(0.5), hw.x), select(G, fh.mul(0.5), hw.y)), size.mul(0.5)))
          const hh = hash22(c.add(seed)).toVar(), of = hash12(vec2(c.y.mul(1.31), seed.add(3))), on = step(select(sh, 0.14, select(G, mix(WX.office[0], WX.office[1], of.mul(of)), WX.home)), select(sh, hh.x, select(G, awake(hh, 3100), awake(hh, 1500)))).mul(select(sh, 1.6, select(G, 0.2, hh.y.mul(hh.y).mul(1.3).add(0.3))))
          const soft = s.mul(0.30).add(0.10), m = smoothstep(half.x.add(soft), half.x.sub(soft).max(0), abs(q.x)).mul(smoothstep(half.y.add(soft), half.y.sub(soft).max(0), abs(q.y))), inside = step(0, w.x).mul(step(w.x, tot)).mul(step(w.y, top))
          glow.addAssign(mix(vec3(1.0, 0.55, 0.23), vec3(1.0, 0.80, 0.58), select(G, 0.8, hh.y.mul(0.6))).mul(vec3(...LAMP)).mul(on).mul(m).mul(inside).mul(exp(s.mul(-0.55))).mul(ds))
        })
        const mist = vnoise(vec2(W.x.mul(0.10).add(uTime.mul(0.12)), P.y.mul(0.16).sub(uTime.mul(0.05)))).mul(0.9).add(0.45)
        col.addAssign(glow.div(vz.max(0.10)).mul(mist).mul(exp(max(P.y, 0).div(-160)).mul(0.75).add(0.25)).mul(0.11 * (0.45 + 0.55 * WX.street)).mul(mix(1, 0.28, smoothstep(0.2, 0.75, vz))).mul(smoothstep(420, 250, dist)))
      })
    }).Else(() => {
      const s = WX.snow ? snowCover(n.y, P.xz).toVar() : float(0)      // cornices and parapets carry snow
      col.assign(shade({ n: WX.snow ? normalize(mix(bump, snowNormal(n, P.xz, grain(dist)), s)) : bump, ng: n, albedo: mix(wallCol, vec3(0.80, 0.84, 0.90), s), rough: nr.z.mul(0.3).add(0.6) }))
    })
    if (LAKE) col.assign(ledWall(col, P, n))
    return min(col, vec3(900))
  })()
  return m
}
