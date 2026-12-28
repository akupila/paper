import * as THREE from 'three/webgpu'
import { T } from './tsl'
import { uTime, MAP } from './env'
import { vnoise } from './noise'
import { motes } from './particles'
import { cpuHeight, dropHeight, HRES } from './gi'
import { WX, LAMP, LANDMARKS, TERRACES, DEEP } from './weather'
import { landmarkLights } from './props'
import type { City } from './world'
const { Fn, vec2, vec3, vec4, float, attribute, varying, cameraPosition, max, min, exp, pow, select, smoothstep, length, clamp, sin, cos, normalize, cross } = T

/** Street lamps (halo in the damp air, pool on the road, streak in the wet asphalt) and the red beacons on tall roofs.
 *  All of them sit in one static instanced draw; the vertex shader collapses whatever is too far away to matter. */
export function makeLamps(city: City) {
  const A: number[] = [], B: number[] = [], src = city.props.lamp, h = (i: number) => { const x = Math.sin(i * 91.7 + 17.3) * 43758.5453; return x - Math.floor(x) }
  if (WX.lamps) for (let i = 0; i < src.length / 7; i++) { const o = i * 7; A.push(src[o], src[o + 1], src[o + 2], src[o + 3]); B.push(src[o + 4], src[o + 5], 0, h(i)) }
  // beacons: the highest point of every roof above 150 m, one per 70 m
  const tops: [number, number, number][] = [], S = 24, px = MAP / HRES
  for (let j = 0; j + S <= HRES; j += S) for (let i = 0; i + S <= HRES; i += S) { let m = 0, a = 0, b = 0; for (let y = j; y < j + S; y += 2) for (let x = i; x < i + S; x += 2) { const v = cpuHeight(y * HRES + x); if (v > m) { m = v; a = x; b = y } } if (m > 150) tops.push([(a + 0.5) * px - MAP / 2, m, (b + 0.5) * px - MAP / 2]) }
  dropHeight(); tops.sort((a, b) => b[1] - a[1]); const kept: typeof tops = []
  for (const t of tops) if (Math.hypot(t[0], t[2]) > 45 && !kept.some(k => Math.hypot(k[0] - t[0], k[2] - t[2]) < 70)) kept.push(t)
  kept.forEach((t, i) => { A.push(t[0], t[1] + 1.2, t[2], 0); B.push(1, 1, 1, h(i + 5000)) })

  // evening lamps on the ironwork of a landmark
  if (WX.lamps) for (const l of LANDMARKS) { const p = landmarkLights[l.model] ?? [], c = Math.cos(l.yaw), s = Math.sin(l.yaw); for (let i = 0; i < p.length; i += 3) { A.push(p[i] * c + p[i + 2] * s + l.at[0], p[i + 1] + l.at[1], p[i + 2] * c - p[i] * s + l.at[2], 0); B.push(1, 1, l.model === 'matsuri' ? 4 : 2, h(i + 9000)) } }

  // the lamps under parasols and awnings
  if (WX.lamps && TERRACES) for (const [k, out] of [['parasol', 0], ['awning', 0.8]] as const) { const p = city.props[k] ?? []; for (let i = 0; i < p.length; i += 7) { A.push(p[i] + Math.cos(p[i + 3]) * out, p[i + 1], p[i + 2] - Math.sin(p[i + 3]) * out, 0); B.push(1, 1, 3, h(i + 12000)) } }

  // Christmas: a glint on every string of bulbs, and what they throw on the snow
  if (DEEP) for (const [k, z] of [['string', 4], ['glowpool', 5]] as const) { const p = landmarkLights[k] ?? []; for (let i = 0; i < p.length; i += 3) { A.push(p[i], p[i + 1], p[i + 2], 0); B.push(1, 1, z, h(i + 15000)) } }

  const g = new THREE.InstancedBufferGeometry(), P: number[] = [], I: number[] = []
  for (let k = 0; k < 3; k++) { for (const [x, y] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) P.push(x, y, k); I.push(k * 4, k * 4 + 1, k * 4 + 2, k * 4, k * 4 + 2, k * 4 + 3) }
  g.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); g.setIndex(I); g.setAttribute('iA', new THREE.InstancedBufferAttribute(new Float32Array(A), 4)); g.setAttribute('iB', new THREE.InstancedBufferAttribute(new Float32Array(B), 4)); g.instanceCount = A.length / 4
  const m = new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false, depthTest: false, blending: THREE.AdditiveBlending, fog: false, side: THREE.DoubleSide })
  const vQ = varying(vec4(0)), vI = varying(vec3(0)), vW = varying(vec3(0)), vZ = varying(float(0))
  m.vertexNode = Fn(() => {
    const a = attribute('iA', 'vec4'), b = attribute('iB', 'vec4'), p = attribute('position', 'vec3'), beacon = b.z.greaterThan(0.5), iron = b.z.greaterThan(1.5), cafe = b.z.greaterThan(2.5).and(b.z.lessThan(3.5)), string = b.z.greaterThan(3.5).and(b.z.lessThan(4.5)), glow = b.z.greaterThan(4.5), arm = b.x.mul(2.5), cam = cameraPosition
    const head = a.xyz.add(select(beacon, vec3(0, select(cafe, 2.25, 0), 0), vec3(cos(a.w).mul(arm), b.y.mul(9.0), sin(a.w).mul(arm).negate()))).toVar(), to = cam.sub(head).toVar(), far = length(to).toVar(), dir = to.div(far)
    const reach = select(beacon, WX.night ? 2600 : 1500, WX.night ? 1900 : 620), fade = smoothstep(reach, reach.mul(0.55), far).mul(exp(far.mul(WX.night ? -0.0009 : -0.0016))).toVar(), W = head.toVar(), col = vec3(0).toVar()
    const tint = select(b.w.lessThan(0.75), vec3(1, 0.60, 0.27), vec3(1, 0.78, 0.52))
    T.If(p.z.lessThan(0.5), () => {                                      // halo, never smaller than a couple of pixels
      const rt = normalize(cross(vec3(0, 1, 0), dir)), up = cross(dir, rt), s = max(select(string, 1.15, select(iron, 1.7, select(beacon, 2.6, 1.9))), far.mul(select(string, 0.0045, select(iron, 0.0075, 0.011)))); W.addAssign(rt.mul(p.x).add(up.mul(p.y)).mul(s))
      const blink = smoothstep(0.1, 0.9, sin(uTime.mul(2.6).add(b.w.mul(6.28))).mul(0.5).add(0.5)); col.assign(select(iron, vec3(3.4, 1.75, 0.62).mul(b.w.mul(0.5).add(0.75)).mul(select(cafe, 0.55, select(string, 0.62, 1))), select(beacon, vec3(5, 0.22, 0.10).mul(blink.mul(0.95).add(0.05)), tint.mul(4.2 * WX.lamps))))
    }).ElseIf(p.z.lessThan(1.5), () => {                                 // pool
      const R = select(glow, 19, select(cafe, 4.8, 15)); W.assign(vec3(head.x.add(p.x.mul(R)), a.y.add(0.06), head.z.add(p.y.mul(R)))); col.assign(select(glow, vec3(1, 0.56, 0.24).mul(0.30), select(cafe, vec3(1, 0.58, 0.26).mul(0.17), tint.mul(0.30 * WX.lamps))))
    }).Else(() => {                                                      // streak
      const hh = head.y.sub(a.y), H = max(cam.y.sub(a.y), 0.3), d = cam.xz.sub(head.xz).toVar(), D = max(length(d), 0.5).toVar(), e = d.div(D), mir = D.mul(hh).div(hh.add(H)), s0 = mir.mul(0.55), s1 = min(mir.mul(1.7).add(0.5), D.mul(0.92)), al = T.mix(s0, s1, p.x.mul(0.5).add(0.5)), wide = D.mul(0.004).add(0.22)
      W.assign(vec3(head.x.add(e.x.mul(al)).sub(e.y.mul(p.y).mul(wide)), a.y.add(0.06), head.z.add(e.y.mul(al)).add(e.x.mul(p.y).mul(wide))))
      const F = pow(float(1).sub(H.add(hh).div(length(vec2(D, H.add(hh))))), 4).mul(0.97).add(0.03); col.assign(tint.mul(7).mul(F))
    })
    const clip = T.cameraProjectionMatrix.mul(T.cameraViewMatrix).mul(vec4(W, 1)).toVar(), off = far.greaterThan(reach).or(glow.and(p.z.notEqual(1))).or(beacon.and(glow.not()).and(p.z.greaterThan(0.5)).and(cafe.not().or(p.z.greaterThan(1.5)))).or(WX.wet ? false : p.z.greaterThan(1.5))      // no streaks on dry ground
    vQ.assign(vec4(p, select(cafe, 1, 0))); vI.assign(col.mul(fade)); vW.assign(W); vZ.assign(clip.w)
    return select(off, vec4(2, 2, 0.5, 1), clip)
  })()
  m.colorNode = Fn(() => {
    const scene = float(0.05).div(max(motes.depth.sample(T.screenUV).x, 1e-7)), k = float(0).toVar(), r = length(vQ.xy), edge = smoothstep(1, 0.6, r)
    T.If(vQ.z.lessThan(0.5), () => { k.assign(exp(r.mul(r).mul(-70)).mul(2.4).add(exp(r.mul(-5.5)).mul(0.20)).mul(edge).mul(clamp(scene.sub(vZ).add(select(vQ.w.greaterThan(0.5), 0.12, 1.6)).div(select(vQ.w.greaterThan(0.5), 0.12, 1.2)), 0, 1))) })
      .Else(() => {
        const soft = clamp(scene.sub(vZ).add(vZ.mul(0.012)).div(0.05), 0, 1), q = r.mul(15 / 9), f = float(1).div(q.mul(q).add(1))
        k.assign(select(vQ.z.lessThan(1.5), f.mul(f).mul(edge), exp(vQ.y.mul(vQ.y).mul(-4)).mul(smoothstep(1, 0, vQ.x.abs())).mul(vnoise(vW.xz.mul(4)).mul(0.9).add(0.35))).mul(soft))
      })
    return vec4(vI.mul(k).mul(vec3(...LAMP)), 1)
  })()
  const mesh = new THREE.Mesh(g, m); mesh.frustumCulled = false; motes.scene.add(mesh)
  return { mesh, beacons: kept.length, lamps: src.length / 7 }
}
