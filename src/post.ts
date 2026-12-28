import * as THREE from 'three/webgpu'
import { T } from './tsl'
import { upscale } from './upscale'
import { ao } from 'three/addons/tsl/display/GTAONode.js'
import { bloom } from 'three/addons/tsl/display/BloomNode.js'
import { SUN, sunColor, sunDir, uTime, uCam, uFoot, uBias } from './env'
import { CITY } from './city'
import { WX, weather } from './weather'
import { ign, vnoise, hash12, hash22 } from './noise'
import { citySun1, cloudGap } from './shadows'
import { giSample, giEval } from './gi'
import { hazeRadiance, noiseTex } from './sky'
import { motes } from './particles'
const { Fn, vec2, vec3, vec4, float, uniform, pass, mrt, output, velocity, rtt, screenUV, screenCoordinate, mix, max, min, exp, dot, pow, Loop, int, abs, length, normalize, smoothstep, luminance, clamp, select, convertToTexture, If } = T

export type Post = ReturnType<typeof makePost>
export function makePost(renderer: THREE.WebGPURenderer, scene: THREE.Scene, stage: THREE.Scene, camera: THREE.PerspectiveCamera, scale: number, rotor?: (c: any, eye: any, to: any) => void) {
  const sp = pass(scene, camera, { samples: 0 }); sp.setMRT(mrt({ output, velocity })); sp.setResolutionScale(scale); sp.transparent = true
  const color = sp.getTextureNode('output'), depth = sp.getTextureNode('depth'), vel = sp.getTextureNode('velocity')
  const invP = uniform(new THREE.Matrix4()), camW = uniform(new THREE.Matrix4()), camP = uniform(new THREE.Vector3())
  const worldAt = (uv: any, d: any) => { const c = vec4(uv.x.mul(2).sub(1), uv.y.oneMinus().mul(2).sub(1), d, 1), v = invP.mul(c); return camW.mul(vec4(v.xyz.div(v.w), 1)).xyz }

  // ---- volumetric air: haze, sun shafts between towers and mist on the river
  const steps = uniform(22, 'int'), hazeK = uniform(0.75 * WX.haze), shaftK = uniform(1), rainbow = uniform(WX.rainbow), veilK = uniform(0.0044 * CITY.veil * WX.veil)
  const phase = (mu: any, g: number) => float(0.0796 * (1 - g * g)).div(pow(float(1 + g * g).sub(mu.mul(2 * g)), 1.5))
  // three layers: valley haze, ragged fog banks drifting between the towers, and a wall of haze that swallows the outer boroughs
  const drift = vec3(uTime.mul(-2.1), uTime.mul(0.25), uTime.mul(-4.4)), far = (p: any) => smoothstep(1200, 4600, length(p.xz)).mul(0.00085).mul(exp(max(p.y, 0).div(-330)))
  // thickens with distance from the viewer: a few blocks stay crisp, then the city dissolves. It thins out towards the open sky, which keeps the sun and clouds
  const veil = (p: any) => { const q = p.sub(uCam), l = length(q).toVar(); return smoothstep(130, 1150, l).mul(veilK).mul(exp(max(p.y, 0).div(-420))).mul(smoothstep(0.13, -0.01, q.y.div(l)).mul(0.95).add(0.05)) }
  // Fog layers are thinner than a step of the ray. Sampling them at one point per step is hit or miss, which shows as grain; so each step takes the exact mean of a layer's
  // profile between the heights where it begins and ends, `a` and `b`.
  // The sea breeze keeps the air over the harbour clear, all the way to the Statue of Liberty; behind her the far shore dissolves as everything else does
  const bay = (CITY as { bay?: { to: number[], from: number, end: number, air: Record<string, number> } }).bay, fresh = (p: any): any => { if (!bay) return float(1); const along = p.x.mul(bay.to[0]).add(p.z.mul(bay.to[1])).toVar(); return mix(1, bay.air[weather], smoothstep(bay.from, bay.from + 550, along).mul(smoothstep(bay.end + 1500, bay.end, along))) }
  const span = (a: any, b: any, whole: (h: any) => any, at: (h: any) => any) => { const d = b.sub(a).toVar(); return select(abs(d).greaterThan(0.5), whole(b).sub(whole(a)).div(select(abs(d).greaterThan(0.5), d, 1)), at(a.add(b).mul(0.5))) }
  const layer = (a: any, b: any, s: number) => span(a, b, h => exp(h.div(-s)).mul(-s), h => exp(h.div(-s)))
  // on winter mornings Dubai wakes under a sea of fog, with only the towers above it: exp(-q^3), whose integral is very nearly q / (1 + (q / 0.893)^4.5)^(1 / 4.5)
  const sea = (a: any, b: any, wave: any) => { const H = wave.mul(70).add(62).toVar(); return span(a, b, h => { const q = h.div(H); return q.div(pow(pow(q.div(0.893), 4.5).add(1), 1 / 4.5)).mul(H) }, h => { const q = h.div(H); return exp(q.mul(q).mul(q).negate()) }).mul(0.0105 * WX.sea) }
  /** Mean density of a step: patchiness from its sample point `p`, height profile from its two ends. */
  const density = (p: any, ya: any, yb: any) => {
    const h = max(p.y, 0), a = max(ya, 0).toVar(), b = max(yb, 0).toVar(), n = T.texture3D(noiseTex, p.sub(drift).div(vec3(900, 420, 900))).level(0).toVar(), n2 = T.texture3D(noiseTex, p.sub(drift.mul(1.4)).div(vec3(310, 190, 310))).level(0).z
    const body = n.w.mul(0.7).add(n2.mul(0.3)), river = smoothstep(-1500, -2500, p.x).mul(layer(a, b, 38)).mul(0.0012)
    const low = layer(a, b, 48).mul(smoothstep(0.40, 0.72, body)).mul(0.0021 * WX.low), banks = exp(h.sub(205).div(75).pow(2).negate()).mul(smoothstep(0.50, 0.74, body)).mul(0.0017 * WX.banks)
    const street = layer(a, b, 16).mul(n2.mul(0.9).add(0.35)).mul(0.0024 * WX.street)      // rain steaming off the warm streets, where the windows and lamps can light it
    return street.add(exp(h.div(-300)).mul(0.00030)).add(0.00003).add(low).add(banks).add(river).add(far(p)).add(veil(p)).add(WX.sea ? sea(a, b, body) : 0).mul(hazeK).mul(fresh(p))
  }
  const airRes = { value: 0.4 }      // mist has no fine detail of its own; its edges come from the depth-aware blend below
  const air = rtt(Fn(() => {
    const uv = T.uv(), d = depth.sample(uv).x.toVar(), P = worldAt(uv, max(d, 1e-7)).toVar(), dv = P.sub(camP).toVar(), full = length(dv).toVar(), rd = dv.div(full).toVar()
    const isSky = d.lessThan(1e-6), end = select(isSky, 13000, min(full, 13000)).toVar(), mu = dot(rd, sunDir).toVar()
    const near = min(end, 2300).toVar(), j = ign().toVar(), acc = vec3(0).toVar(), tr = float(1).toVar(), prev = float(0).toVar(), amb = vec3(0).toVar()
    const ph = phase(mu, 0.54).mul(0.30).add(phase(mu, 0.22).mul(0.50)).toVar()
    // where fog lies below the viewer, a quarter of the steps cross the clear air and the rest are spent in the fog
    const into = WX.sea ? camP.y.sub(135).div(max(rd.y.negate(), 1e-3)).max(0).toVar() : float(0), hit = into.lessThan(near), clear = WX.sea ? select(hit, into, 0).toVar() : float(0), share = smoothstep(0, 150, clear).mul(0.25).add(1e-4).toVar()
    const curve = (f: any) => f.mul(f).mul(0.75).add(f.mul(0.25)), reach = (f: any) => WX.sea ? select(f.lessThan(share), clear.mul(f.div(share)), clear.add(near.sub(clear).mul(curve(f.sub(share).div(float(1).sub(share)))))) : near.mul(curve(f))
    Loop({ start: int(0), end: steps, type: 'int', condition: '<' }, ({ i }: any) => {
      const t = reach(float(i).add(j).div(float(steps)).toVar()).toVar(), t1 = reach(float(i).add(1).div(float(steps)).toVar()).toVar(), dt = t1.sub(prev).toVar(), ya = camP.y.add(rd.y.mul(prev)).toVar(), yb = camP.y.add(rd.y.mul(t1)).toVar(); prev.assign(t1)      // toVar matters: read `prev` before it moves on, or every step has zero length
      const p = camP.add(rd.mul(t)).toVar(), sg = density(p, ya, yb).toVar(), a = float(1).sub(exp(sg.mul(dt).negate())), s = WX.below ? float(0) : citySun1(p)      // after sunset there are no beams to trace
      If(i.bitAnd(1).equal(0), () => { amb.assign(giEval(giSample(p), rd, 0.3)) })      // bounced light changes slowly: every other step is plenty
      acc.addAssign(sunColor.mul(s).mul(ph).mul(shaftK.mul(2.1)).add(amb.mul(0.55)).mul(a).mul(tr)); tr.mulAssign(float(1).sub(a))
    })
    // past the shadowed range: a few long strides through the far haze, still lit through the cloud gaps
    If(end.greaterThan(near), () => {
      const hz = hazeRadiance(normalize(vec3(rd.x, WX.night ? 0.022 : 0.045, rd.z))).toVar(), n = 6
      Loop({ start: int(0), end: int(n), type: 'int', condition: '<' }, ({ i }: any) => {
        const f = float(i).add(j).div(n), f1 = float(i).add(1).div(n), f0 = float(i).div(n), rest = end.sub(near), p = camP.add(rd.mul(near.add(rest.mul(f.mul(f))))).toVar(), dt = rest.mul(f1.mul(f1).sub(f0.mul(f0))), y = (f: any) => max(camP.y.add(rd.y.mul(near.add(rest.mul(f.mul(f))))), 0).toVar()
        const sg = exp(max(p.y, 0).div(-300)).mul(0.00024).add(far(p)).add(veil(p)).add(0.000012).add(WX.sea ? sea(y(f0), y(f1), float(0.5)) : 0).mul(hazeK).mul(fresh(p)), a = float(1).sub(exp(sg.mul(dt).negate()))
        acc.addAssign(hz.mul(WX.night ? 1.15 : 0.50)      // without sunlight in the air, haze is lit by the sky alone
          .add(sunColor.mul(ph).mul(cloudGap(p)).mul(shaftK.mul(0.9))).mul(a).mul(tr)); tr.mulAssign(float(1).sub(a))
      })
    })
    // the shower that just passed still hangs in the east: a rainbow, 42 degrees around the point opposite the sun, with its faint reversed twin
    If(mu.lessThan(-0.55), () => {
      const an = T.acos(mu.negate().clamp(-1, 1)).mul(57.2958), g = (c: number, w: number) => { const q = an.sub(c).div(w); return exp(q.mul(q).negate()) }
      const bow = vec3(g(42.3, 0.75), g(41.4, 0.70), g(40.5, 0.75)).add(vec3(g(50.6, 1.2), g(51.8, 1.1), g(53.0, 1.2)).mul(0.22)).add(smoothstep(42, 38, an).mul(0.10))
      acc.addAssign(bow.mul(sunColor).mul(vec3(0.013, 0.022, 0.046)).mul(float(1).sub(exp(end.div(-1500)))).mul(smoothstep(-0.12, 0.05, rd.y)).mul(rainbow))
    })
    return vec4(acc, tr)
  })(), null, null, { resolutionScale: scale * airRes.value, depthBuffer: false })

  // ---- contact occlusion, half resolution
  const gtao: any = ao(depth as any, null as any, camera); gtao.resolutionScale = scale * 0.5; gtao.samples.value = 8; gtao.scale.value = 1.15; gtao.useTemporalFiltering = true
  // the radius follows distance (reversed depth is near / z): a fixed 2 m one spans the whole screen up close, and a handful of samples cannot cover that
  gtao.radius = clamp(float(0.05).div(max(depth.sample(T.uv()).x, 1e-6)).mul(0.16), 0.07, 2.2); gtao.thickness = gtao.radius.mul(0.7)
  const aoRaw = gtao.getTextureNode()
  // the sampling noise repeats every 5 x 5 pixels, so a depth-aware 5 x 5 average removes it without crossing edges
  const aoBlur = rtt(Fn(() => {
    const uv = T.uv(), ts = vec2(1).div(vec2(aoRaw.size(0))), l0 = float(1).div(max(depth.sample(uv).x, 1e-6)).toVar(), o = float(0).toVar(), w = float(0).toVar()
    for (let y = -2; y <= 2; y++) for (let x = -2; x <= 2; x++) { const q = uv.add(vec2(x, y).mul(ts)), k = float(1).div(abs(float(1).div(max(depth.sample(q).x, 1e-6)).sub(l0)).div(l0).mul(60).add(0.05)); o.addAssign(aoRaw.sample(q).r.mul(k)); w.addAssign(k) }
    return vec4(o.div(w), 0, 0, 1)
  })(), null, null, { resolutionScale: scale * 0.5, depthBuffer: false }), aoTex = aoBlur

  const lit = rtt(Fn(() => {
    const uv = T.uv(), d0 = depth.sample(uv).x, c = color.sample(uv).rgb.toVar(), ts = vec2(1).div(vec2(air.size(0)))
    // depth-aware upsample of the half-resolution buffers
    const A = vec4(0).toVar(), o = float(0).toVar(), w = float(0).toVar(), l0 = float(1).div(max(d0, 1e-6))
    for (const [x, y] of [[-0.5, -1.5], [1.5, -0.5], [-1.5, 0.5], [0.5, 1.5], [0.5, -0.5], [-0.5, 0.5], [0, 0]]) {      // wide enough to average the sampling noise of the mist
      const q = uv.add(vec2(x, y).mul(ts)), l = float(1).div(max(depth.sample(q).x, 1e-6)), k = float(1).div(abs(l.sub(l0)).div(l0).mul(40).add(0.05))
      A.addAssign(air.sample(q).mul(k)); o.addAssign(aoTex.sample(q).r.mul(k)); w.addAssign(k)
    }
    A.divAssign(w); o.divAssign(w)
    const occ = select(d0.lessThan(1e-6), 1, mix(o, 1, smoothstep(2, 14, luminance(c)).mul(0.6)))
    const h = clamp(c.mul(occ).mul(A.a).add(A.rgb), 0, 400).toVar(); rotor?.(h, camP, worldAt(uv, max(d0, 1e-7)).sub(camP)); return vec4(h.div(luminance(h).mul(0.25).add(1)), 1)
  })(), null, null, { resolutionScale: scale, depthBuffer: false })

  const tn: any = upscale(lit, depth, vel, camera)
  motes.depth = depth; const mp = pass(motes.scene, camera, { samples: 0, depthBuffer: false }); mp.setResolutionScale(0.6); const moteTex = mp.getTextureNode()
  const res = tn.getTextureNode ? tn.getTextureNode() : convertToTexture(tn)
  const hdr = rtt(Fn(() => { const q = res.sample(T.uv()).rgb.max(0).toVar(); return vec4(q.div(max(float(1).sub(luminance(q).mul(0.25)), 0.004)).min(300), 1) })(), null, null, { depthBuffer: false })

  // ---- the paper plane, drawn separately and laid over the finished background: neither the upscaler, the shutter nor the lens can soften its edges.
  // Its layer is a small window that follows it across the picture, pixel for pixel, rather than a multisampled buffer the size of the screen.
  const paper = new THREE.RenderTarget(16, 16, { type: THREE.HalfFloatType, samples: 4, depthBuffer: true }), paperTex = T.texture(paper.texture), size = new THREE.Vector2(), old = new THREE.Color(), win = motes.window
  const paperAt = (uv: any) => { const q = uv.sub(win.xy).div(win.zw).toVar(), inside = min(min(q.x, q.y), min(q.x.oneMinus(), q.y.oneMinus())); return paperTex.sample(q.clamp(0, 1)).level(0).mul(T.step(0, inside)) }
  /** Coverage is mixed in a compressed range, or a bright sky behind would eat into the antialiased edge. */
  const over = (bg: any, uv: any) => { const p = paperAt(uv).toVar(), w = (c: any) => float(1).div(luminance(c).add(1)), pc = p.rgb.div(max(p.a, 1e-3)), a = w(pc).mul(p.a), b = w(bg).mul(p.a.oneMinus()); return select(p.a.lessThan(0.002), bg, pc.mul(a).add(bg.mul(b)).div(max(a.add(b), 1e-5))) }

  // ---- eye adaptation: log-average of the centre-weighted frame, smoothed over about a second, entirely on the GPU
  const eye = T.instancedArray(new Float32Array([1]), 'float'), adaptK = uniform(1)
  const adapt = Fn(() => {
    const sum = float(0).toVar(), wsum = float(0).toVar()
    Loop({ start: int(0), end: int(120), type: 'int', condition: '<' }, ({ i }: any) => { const a = float(i).mul(2.399963), r = float(i).add(0.5).div(120).sqrt(), q = vec2(a.cos(), a.sin()).mul(r).mul(0.49).add(vec2(0.5, 0.55)), l = clamp(Fn(() => { const y = luminance(T.texture(lit.renderTarget.texture, q).level(0).rgb).toVar(); return y.div(max(float(1).sub(y.mul(0.25)), 0.01)) })(), 0.01, 6), w = float(1.15).sub(r); sum.addAssign(l.log().mul(w)); wsum.addAssign(w) })
    const avg = sum.div(wsum).exp(), want = clamp(pow(float(0.25).div(avg), 0.62), 0.46, 2.0), e = eye.element(0); e.assign(mix(e, want, adaptK))
  })().compute(1)
  const eyeV = T.storage(eye.value, 'float', 1).toReadOnly().element(0)

  // ---- lens
  const expo = uniform(WX.expo), exposure = expo.mul(eyeV), sunScreen = uniform(new THREE.Vector3(0.5, 0.5, 0)), aspect = uniform(1.6), speed = uniform(0), uSpark = uniform(1)
  // ---- lens focus: on the balcony the plane is a hand's breadth away and the city is not; in flight the lens is stopped down, and only what is far off softens.
  // Everything in the background blurs together, street lamps included, so each point of light opens into a disc. `lensIn` holds the picture weighted by how far out of focus it is,
  // so that sharp things never bleed into the blur, and its mip levels stand in for the gaps between the samples: a few dozen are enough, without any noise.
  const focus = uniform(1.5), aperture = uniform(0), nearK = uniform(1), cocAt = (uv: any) => { const d = float(1).div(focus).sub(depth.sample(uv).x.mul(20)).toVar(); return clamp(max(d, d.negate().mul(nearK)).mul(aperture), 0, 0.02) }
  const lensIn: any = rtt(Fn(() => { const uv = T.uv(), w = clamp(cocAt(uv).div(0.0022), 0.002, 1), l = moteTex.sample(uv).rgb; return vec4(hdr.sample(uv).rgb.add(l.mul(uSpark)).min(90).mul(w), w) })(), null, null, { resolutionScale: 0.5, depthBuffer: false, generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter })
  const TAPS = 56, lens: any = rtt(Fn(() => {
    const uv = T.uv(), c0 = cocAt(uv).toVar(), acc = vec4(0).toVar()
    If(c0.greaterThan(0.0003), () => {
      const lod = max(c0.mul(float(lensIn.size(0).y)).mul(Math.sqrt(Math.PI / TAPS)).mul(1.15).log2(), 0).toVar()
      Loop({ start: int(0), end: int(TAPS), type: 'int', condition: '<' }, ({ i }: any) => { const f = float(i).add(0.5).div(TAPS), a = float(i).mul(2.399963); acc.addAssign(lensIn.sample(uv.add(vec2(a.cos().div(aspect), a.sin()).mul(f.sqrt().mul(c0)))).level(lod).mul(f.mul(0.5).add(0.75))) })      // a little brighter towards the rim, as real lenses are
    })
    return vec4(acc.rgb.div(max(acc.a, 1e-4)), smoothstep(0.0003, 0.0016, c0))
  })(), null, null, { resolutionScale: 0.5, depthBuffer: false })

  // the exposed picture at half size, plane included: all that bloom and glare need
  const half = rtt(Fn(() => { const uv = T.uv(), c = hdr.sample(uv).rgb.toVar(); If(aperture.greaterThan(0.0001), () => { const k = lens.sample(uv).toVar(); c.assign(mix(c, k.rgb, k.a)) }); return vec4(over(c, uv).mul(exposure), 1) })(), null, null, { resolutionScale: 0.5, depthBuffer: false })
  const bl: any = bloom(half, 0.40, 0.74, 1.05); bl.smoothWidth.value = 0.6
  const bt = bl.getTextureNode(), sunVis = uniform(0), blurK = uniform(0.42), blurTaps = uniform(9, 'int')

  // ---- glare: light bleeding radially out of the sun past every silhouette, plus an anamorphic streak and faint ghosts
  const glare = rtt(Fn(() => {
    const uv = T.uv(), to = sunScreen.xy.sub(uv).toVar(), acc = vec3(0).toVar(), j = ign(), N = 28, w = float(1).toVar()
    If(sunVis.greaterThan(0.01), () => {
      Loop({ start: int(0), end: int(N), type: 'int', condition: '<' }, ({ i }: any) => {
        const q = uv.add(to.mul(float(i).add(j).div(N).mul(0.92))), ins = smoothstep(0, 0.03, min(min(q.x, q.y), min(q.x.oneMinus(), q.y.oneMinus())))
        acc.addAssign(half.sample(q.clamp(0, 1)).rgb.sub(1.1).clamp(0, 3.5).mul(w).mul(ins)); w.mulAssign(0.960)
      })
      acc.mulAssign(float(1).div(N).mul(sunVis).mul(exp(length(to.mul(vec2(aspect, 1))).mul(-1.15))))
    })
    const st = vec3(0).toVar(); Loop({ start: int(-28), end: int(29), type: 'int', condition: '<' }, ({ i }: any) => { st.addAssign(bt.sample(uv.add(vec2(float(i).add(j).mul(0.011), 0))).rgb.sub(0.12).max(0).mul(exp(abs(float(i)).mul(-0.075)))) })
    const gh = vec3(0).toVar(), c = uv.sub(0.5)
    for (const [k, s, col] of [[-0.42, 0.9, [1, 0.55, 0.25]], [-0.85, 0.55, [0.35, 0.75, 0.6]], [-1.5, 0.45, [0.9, 0.35, 0.2]], [0.38, 0.4, [0.4, 0.5, 1]]] as [number, number, number[]][]) gh.addAssign(bt.sample(c.mul(1 / k).add(0.5).clamp(0, 1)).rgb.sub(0.35).max(0).mul(vec3(col[0], col[1], col[2])).mul(s).mul(smoothstep(0.75, 0.2, length(c.mul(1 / k)))))
    return vec4(acc.mul(vec3(...WX.glare)).mul(0.85).add(st.mul(vec3(0.021, 0.017, 0.018))).add(gh.mul(0.022).mul(sunVis)), 1)
  })(), null, null, { resolutionScale: 0.18, depthBuffer: false })
  const bars = uniform(0), sharpK = uniform(0.55), grainK = uniform(0.015)
  const out = Fn(() => {
    const uv = screenUV, c2 = uv.sub(0.5).mul(vec2(aspect, 1)), r2 = dot(c2, c2).toVar(), dir = uv.sub(0.5)
    // shutter blur along the motion vectors; each tap also carries a slice of the spectrum towards the frame edge
    // a smear of a pixel or two reads as softness, not as speed: it is left out
    const v0 = vel.sample(uv).xy.mul(vec2(0.5, -0.5)).mul(blurK).toVar(), vl = length(v0).toVar(); const vpx = vl.mul(float(hdr.size(0).x)).toVar(); v0.mulAssign(min(float(0.028).div(max(vl, 1e-5)), 1).mul(smoothstep(1, 5, vpx))); const c = vec3(0).toVar(), ws = vec3(0).toVar(), jt = ign().sub(0.5)
    // as many taps as the smear is long: one where nothing moves
    const M = clamp(int(length(v0.add(dir.mul(r2).mul(0.004))).mul(float(hdr.size(0).x)).mul(0.6)).add(1), 1, blurTaps).toVar(), Mf = float(M).toVar()
    Loop({ start: int(0), end: M, type: 'int', condition: '<' }, ({ i }: any) => {
      const f = float(i).add(0.5).add(jt.mul(select(M.equal(1), 0, 1))).div(Mf).sub(0.5).toVar(), q = uv.add(v0.mul(f)).add(dir.mul(r2).mul(f).mul(0.004)), vq = length(vel.sample(q).xy.mul(vec2(0.5, -0.5)).mul(blurK))
      const k = vec3(f.mul(1.7).add(1), 1, f.mul(-1.7).add(1)).mul(select(vl.lessThan(0.0008), 1, clamp(vq.div(max(vl, 1e-5)).mul(1.4), 0.02, 1)))      // the plane, still in frame, must not smear into the city
      const s = hdr.sample(q).rgb.toVar(), kk = k.div(luminance(s).mul(exposure).mul(1.5).add(1)); c.addAssign(s.mul(kk)); ws.addAssign(kk)      // bright taps count for less, or lone ones show up as dots
    })
    c.assign(c.div(ws).mul(exposure))
    // contrast-adaptive sharpening (AMD's RCAS): restores the edge contrast that upscaling costs, and holds back where it would ring
    const step1 = vec2(1).div(vec2(hdr.size(0))), tap = (x: number, y: number) => { const s = hdr.sample(uv.add(vec2(x, y).mul(step1))).rgb.mul(exposure).toVar(); return s.div(luminance(s).add(1)).toVar() }
    const sb = tap(0, -1), sd = tap(-1, 0), sf = tap(1, 0), sh = tap(0, 1), se = c.div(luminance(c).add(1)).toVar(), mn = min(min(sb, sd), min(sf, sh)).toVar(), mx = max(max(sb, sd), max(sf, sh)).toVar()
    const lob = max(mn.div(mx.mul(4).max(1e-4)).negate(), mx.oneMinus().div(mn.mul(4).sub(4).min(-1e-4))).toVar(), lobe = max(float(-0.1875), min(max(max(lob.x, lob.y), lob.z), 0)).mul(sharpK).mul(smoothstep(9, 2, vpx)).toVar()
    const cs = sb.add(sd).add(sf).add(sh).mul(lobe).add(se).div(lobe.mul(4).add(1)).max(0).toVar(); c.assign(cs.div(max(luminance(cs).oneMinus(), 0.004)))
    // small buffers are read through a little tent filter, which hides their sampling noise and steps
    const tent = (t: any, w: number) => { const e = vec2(w).div(vec2(t.size(0))), s = vec4(0).toVar(); for (const [x, y] of [[0.4, 1], [-1, 0.4], [-0.4, -1], [1, -0.4]]) s.addAssign(t.sample(uv.add(vec2(x, y).mul(e)))); return s.mul(0.25) }
    c.addAssign(moteTex.sample(uv).rgb.mul(exposure))
    If(aperture.greaterThan(0.0001), () => { const k = tent(lens, 0.7).toVar(); c.assign(mix(c, k.rgb.mul(exposure), k.a.mul(smoothstep(14, 5, vpx)))) })
    c.assign(over(c.div(exposure), uv).mul(exposure))
    const b = bt.sample(uv).rgb
    // dusty glass, driven only by what actually blooms
    const cellD = (k: number) => { const g = c2.mul(k), id = g.floor(), h = hash22(id.add(k)), o = length(g.fract().sub(h.mul(0.6).add(0.2))), rad = h.x.mul(h.x).mul(0.17).add(0.02); return smoothstep(rad, rad.mul(0.55), o).mul(h.y) }
    const dust = cellD(9).mul(0.5).add(cellD(23).mul(0.8)).add(vnoise(c2.mul(7)).mul(0.10)).mul(smoothstep(0.02, 0.5, r2))
    const gl = tent(glare, 1.1).rgb; c.addAssign(b); c.addAssign(gl); c.addAssign(vec3(1, 0.30, 0.10).mul(b).mul(WX.halation));      // halation: red-orange light scattered back through the film base
     c.addAssign(b.add(gl).min(1.5).mul(dust).mul(0.13))
    c.mulAssign(float(1).sub(smoothstep(0.08, 0.95, r2).mul(0.68)))
    c.mulAssign(float(1).add(exp(luminance(c).mul(-7)).mul(0.75)))      // open up deep shade so backlit streets keep their detail
    c.mulAssign(vec3(...WX.balance))      // white balance, as the camera would be set for this light
    const g = T.acesFilmicToneMapping(c, float(1)).toVar(), l0 = luminance(g).toVar()
    // print-style grade: weighty contrast, teal in the shadows, amber in the lights
    g.assign(mix(vec3(l0), g, mix(1.28 * WX.sat, 1.08 * WX.sat, smoothstep(0.2, 0.9, l0)))); g.assign(g.clamp(0, 1)); g.assign(mix(g, g.mul(g).mul(vec3(3).sub(g.mul(2))), 0.42))
    const l = luminance(g); g.assign(g.mul(mix(vec3(...WX.shade), vec3(...WX.light), smoothstep(0.03, 0.50, l)))); g.addAssign(vec3(0.002, 0.006, 0.010))
    const grain = hash12(screenCoordinate.xy.add(uTime.mul(61).fract().mul(500))).sub(0.5).mul(grainK).mul(float(1).sub(l.mul(0.7)))
    const band = float(0.5).sub(aspect.div(2.1).mul(0.5)).max(0).mul(bars), edge = min(uv.y, uv.y.oneMinus())
    return vec4(g.add(grain).max(0).mul(smoothstep(band.sub(0.0004), band.add(0.0004), edge.add(select(bars.greaterThan(0.001), 0, 1)))), 1)
  })()
  const pipe = new THREE.RenderPipeline(renderer); pipe.outputColorTransform = false; pipe.outputNode = T.renderOutput(out, THREE.NoToneMapping, THREE.SRGBColorSpace)
  const v = new THREE.Vector3(), fwd = new THREE.Vector3(), eye1 = new THREE.PerspectiveCamera(), crop = new THREE.Matrix4(); eye1.matrixAutoUpdate = eye1.matrixWorldAutoUpdate = false
  /** Aims the plane's window: a whole number of screen pixels around its outline. False when it is out of sight. */
  const frame = () => {
    const mesh = stage.children[0]; let x0 = 1e9, y0 = 1e9, x1 = -1e9, y1 = -1e9, near = false
    for (let i = 0; i < 8; i++) { v.set(i & 1 ? 0.18 : -0.18, i & 2 ? 0.08 : -0.08, i & 4 ? 0.21 : -0.26).applyMatrix4(mesh.matrixWorld).applyMatrix4(camera.matrixWorldInverse); if (v.z > -0.06) { near = true; break } v.applyMatrix4(camera.projectionMatrix); const x = (v.x * 0.5 + 0.5) * size.x, y = (0.5 - v.y * 0.5) * size.y; x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y) }
    if (near) { x0 = y0 = 0; x1 = size.x; y1 = size.y }
    x0 = Math.max(0, Math.floor(x0) - 3); y0 = Math.max(0, Math.floor(y0) - 3); x1 = Math.min(size.x, Math.ceil(x1) + 3); y1 = Math.min(size.y, Math.ceil(y1) + 3)
    if (x1 <= x0 || y1 <= y0) { win.value.set(2, 2, 1, 1); return false }
    // grows when the plane fills more of the picture, in coarse steps, and never shrinks: reallocating costs more than the spare pixels
    const w = Math.max(paper.width, Math.min(size.x, Math.ceil((x1 - x0) / 256) * 256), 768), h = Math.max(paper.height, Math.min(size.y, Math.ceil((y1 - y0) / 256) * 256), 512); if (paper.width !== w || paper.height !== h) paper.setSize(w, h)
    x0 = Math.floor((x0 + x1 - w) / 2); y0 = Math.floor((y0 + y1 - h) / 2); win.value.set(x0 / size.x, y0 / size.y, w / size.x, h / size.y)
    const sx = size.x / w, sy = size.y / h, cx = (2 * x0 + w) / size.x - 1, cy = 1 - (2 * y0 + h) / size.y
    eye1.matrixWorld.copy(camera.matrixWorld); eye1.matrixWorldInverse.copy(camera.matrixWorldInverse); eye1.projectionMatrix.copy(camera.projectionMatrix).premultiply(crop.set(sx, 0, 0, -cx * sx, 0, sy, 0, -cy * sy, 0, 0, 1, 0, 0, 0, 0, 1)); eye1.projectionMatrixInverse.copy(eye1.projectionMatrix).invert(); eye1.near = camera.near; eye1.far = camera.far; (eye1 as any)._reversedDepth = camera.reversedDepth; eye1.coordinateSystem = camera.coordinateSystem
    return true
  }
  return {
    pipe, exposure: expo, bloom: bl, gtao, steps, hazeK, shaftK, veilK, taau: tn, pass: sp, speed, blurK, blurTaps, focus, aperture, nearK, spark: uSpark, bars, rainbow, grainK,
    sharpK, airRes,
    /** The buffers a picture passes through, in order. */
    chain: () => ({ scene: sp.renderTarget, air: (air as any).renderTarget, lit: (lit as any).renderTarget, upscaled: (tn as any)._resolveRenderTarget, hdr: (hdr as any).renderTarget, half: (half as any).renderTarget, paper }) as Record<string, THREE.RenderTarget | undefined>,
    setScale(s: number) { uFoot.value = s; uBias.value = Math.log2(s) - 0.25; sp.setResolutionScale(s); air.setResolutionScale(s * airRes.value); lit.setResolutionScale(s); gtao.resolutionScale = s * 0.5; aoBlur.setResolutionScale(s * 0.5) },
    render() {
      lensIn.autoUpdate = lens.autoUpdate = aperture.value > 0.0001      // stopped right down, the lens costs nothing
      camera.updateMatrixWorld(); invP.value.copy(camera.projectionMatrixInverse); camW.value.copy(camera.matrixWorld); camP.value.copy(camera.position); aspect.value = camera.aspect; if (camera.aspect < 1) bars.value = 0      // on an upright phone they would leave a mere strip
      v.copy(SUN).multiplyScalar(1000).add(camera.position).project(camera); sunScreen.value.set(v.x * 0.5 + 0.5, 0.5 - v.y * 0.5, 0); const o = Math.max(Math.abs(v.x), Math.abs(v.y)); sunVis.value = !WX.below && camera.getWorldDirection(fwd).dot(SUN) > 0.05 ? THREE.MathUtils.clamp((1.9 - o) / 0.9, 0, 1) : 0
      renderer.getDrawingBufferSize(size); if (frame()) {
        const rt = renderer.getRenderTarget(), alpha = renderer.getClearAlpha(); renderer.getClearColor(old as any); renderer.setClearColor(0x000000, 0); renderer.setRenderTarget(paper); renderer.render(stage, eye1); renderer.setRenderTarget(rt); renderer.setClearColor(old, alpha)
      }
      pipe.render(); renderer.compute(adapt); adaptK.value = 0.025
    },
  }
}
