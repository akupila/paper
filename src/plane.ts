import * as THREE from 'three/webgpu'
import { T } from './tsl'
import { uTime, sunDir } from './env'
import { shade, viewDir } from './shading'
import { planeMap, planeSelf, citySun1 } from './shadows'
import { motes } from './particles'
import { WX } from './weather'
import { glowOn } from './glow'
import { vnoise, hash12 } from './noise'
const { Fn, vec2, vec3, float, attribute, varying, positionPrevious, normalize, cross, dFdx, dFdy, positionWorld, select, dot, abs, smoothstep, mix, uniform, fract, fwidth, sin, clamp } = T

export const LEN = 0.42
/** Points the dart can stand on: nose, keel tail, both wing tips. */
const FEET = [[0, -0.007, -0.235], [0, -0.058, 0.185], [0.1505, 0.021, 0.185], [-0.1505, 0.021, 0.185]].map(a => new THREE.Vector3(...a as [number, number, number])), foot = new THREE.Vector3()
/** How far the origin sits above a flat surface when the plane rests on it in this attitude. */
export const restHeight = (q: THREE.Quaternion) => Math.max(...FEET.map(f => -foot.copy(f).applyQuaternion(q).y))
/** Lying on nose, keel and right wing tip. */
export const REST = { pitch: -0.123, roll: -0.48 }
export const uFlex = uniform(0), uFlutter = uniform(0), uCrumple = uniform(0)
/** Classic dart. Wings and keel are fine grids so they can bend; every sheet layer from the folding pattern affects light passing through. */
export function makePlane() {
  const P: number[] = [], S: number[] = [], I: number[] = [], NT = 46, NS = 22
  const keel = (t: number) => 0.006 + 0.052 * Math.pow(t, 0.85), body = (t: number) => 0.0035 + 0.005 * t, span = (t: number) => 0.004 + 0.142 * t
  for (const side of [-1, 1]) for (const part of [0, 1]) {          // part 0: wing, 1: keel panel
    const o = P.length / 3
    for (let i = 0; i <= NT; i++) for (let j = 0; j <= NS; j++) {
      const t = i / NT, s = j / NS, z = (t - 0.56) * LEN; let x, y
      if (part === 0) { x = body(t) + span(t) * s; y = x * 0.13 + 0.012 * Math.pow(Math.max(0, (t - 0.86) / 0.14), 2) * Math.min(1, s * 3) - 0.05 * (x * x - body(t) * body(t)) * t + 0.0022 * Math.sin(t * 5 + side) * s }
      else { x = body(t) * (1 - s) + 0.0006 * s; y = -keel(t) * s + body(t) * 0.13 }
      P.push(x * side, y, z); S.push(t, s, part, side)
    }
    for (let i = 0; i < NT; i++) for (let j = 0; j < NS; j++) { const a = o + i * (NS + 1) + j, b = a + 1, c = a + NS + 1, d = c + 1; I.push(...((side > 0) === (part === 0) ? [a, c, b, b, c, d] : [a, b, c, b, d, c])) }
  }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(P, 3)); g.setAttribute('sheet', new THREE.Float32BufferAttribute(S, 4)); g.setIndex(I); g.computeVertexNormals(); g.setAttribute('nrm3', g.attributes.normal)
  const pos = Fn(() => {
    const p = attribute('position', 'vec3').toVar(), q = attribute('sheet', 'vec4'), r = abs(p.x).div(0.15).mul(smoothstep(0, 0.08, q.y))      // nothing moves at the fold itself, or the sky would show through it
    const bend = uFlex.mul(r.mul(r)).mul(0.016).add(uFlutter.mul(sin(uTime.mul(47).add(q.x.mul(5)).add(q.w)).mul(r.mul(r)).mul(q.x).mul(0.005)))
    p.y.addAssign(select(q.z.lessThan(0.5), bend, 0))
    const nose = smoothstep(0.13, 0, q.x).mul(uCrumple); p.addAssign(vec3(vnoise(p.yz.mul(90)).sub(0.5), vnoise(p.xz.mul(80)).sub(0.3), vnoise(p.xy.mul(100)).add(0.4)).mul(nose).mul(0.028))
    positionPrevious.assign(p); return p
  })()
  // The plane is drawn on its own at full resolution with multisampling, not through the temporal upscaler, so its edges stay as sharp as a fold in paper.
  // `cut` hides whatever part of it the city covers; alpha is coverage.
  const material = (cut: boolean) => {
  const m = new THREE.MeshBasicNodeMaterial({ side: THREE.DoubleSide, fog: false }); m.positionNode = pos; if (cut) { m.transparent = true; m.blending = THREE.NoBlending; m.depthWrite = true; m.forceSinglePass = true }
  const sh = varying(attribute('sheet', 'vec4'))
  m.colorNode = Fn(() => {
    const V = viewDir().toVar(), P = positionWorld, t = sh.x, s = sh.y, wing = sh.z.lessThan(0.5)
    const ng = normalize(cross(dFdx(P), dFdy(P))).toVar(); ng.mulAssign(select(dot(ng, V).lessThan(0), -1, 1))
    const smoothN = normalize(T.modelWorldMatrix.mul(T.vec4(varying(attribute('nrm3', 'vec3')), 0)).xyz).toVar(); smoothN.mulAssign(select(dot(smoothN, V).lessThan(0), -1, 1))
    // sheet coordinates in millimetres
    const mm = vec2(t.mul(420), s.mul(t.mul(142).add(4)).add(select(wing, 0, 300))).toVar()
    // folding pattern: layers stack up towards the nose and centreline
    const e1 = s.sub(0.60), e2 = s.sub(0.33).sub(t.mul(0.10)), crease = (e: any) => smoothstep(0.012, 0, abs(e)), edge = (e: any) => smoothstep(0.02, 0, e).mul(smoothstep(-0.006, 0, e))
    const layers = float(1).add(select(e1.lessThan(0), 1, 0)).add(select(e2.lessThan(0), 1, 0)).add(select(t.lessThan(0.30), 1, 0)).add(select(wing, 0, 1)).toVar()
    // fibres finer than a pixel would sparkle, so they give way to coarser ones as the plane gets smaller on screen
    const fine = smoothstep(0.42, 0.12, T.max(fwidth(mm.x), fwidth(mm.y))).toVar(), fib = mix(vnoise(mm.mul(vec2(0.16, 0.30))).mul(0.4).add(0.3), vnoise(mm.mul(vec2(1.1, 3.1))).mul(0.5).add(vnoise(mm.mul(vec2(4.7, 2.2)).add(9)).mul(0.5)), fine).toVar(), wav = vec2(vnoise(mm.mul(0.045)), vnoise(mm.mul(0.045).add(40))).sub(0.5).mul(mix(0.12, 1, smoothstep(0.08, 0.45, abs(dot(ng, sunDir)))))      // light that skims the sheet would turn every wave into a blotch
    const n = normalize(smoothN.add(vec3(wav.x.mul(0.30), wav.y.mul(0.16), wav.x.mul(-0.22))).add(vec3(fib.sub(0.5).mul(0.16), 0, vnoise(mm.mul(2.3)).sub(0.5).mul(0.16).mul(fine))).add(V.mul(-0.10).mul(edge(e1).add(edge(e2)))))
    const fw = fwidth(mm.y).add(0.001), rule = smoothstep(fw.add(0.22), 0.1, abs(fract(mm.y.div(7.1)).sub(0.5)).mul(7.1)).mul(clamp(float(0.3).div(fw), 0, 1)).mul(select(wing, 1, 0))
    const paper = vec3(0.60, 0.585, 0.55).mul(fib.mul(0.13).add(0.90)).toVar()
    paper.assign(mix(paper, vec3(0.42, 0.55, 0.72), rule.mul(0.5)))
    paper.mulAssign(float(1).sub(crease(e1.add(0.004)).mul(0.22)).sub(crease(e2.add(0.004)).mul(0.22)).sub(smoothstep(0.035, 0, s).mul(select(wing, 0.16, 0.05)))); paper.mulAssign(hash12(T.floor(mm.mul(2))).sub(0.5).mul(0.02).mul(fine).add(1))
    const body = vec3(1, 0.80, 0.56).mul(paper).mul(T.exp(layers.mul(-0.62))).mul(1.0)   // light through the sheets, warmer with each layer
    const lit = shade({ n, ng, sun: citySun1(P.add(ng.mul(0.05))).mul(planeSelf(P.add(ng.mul(0.002)))), albedo: paper, rough: 1, matte: true, trans: body, ao: select(wing, mix(0.72, 1, smoothstep(0, 0.25, s)), 0.8) }).toVar()
    if (WX.night) lit.mulAssign(1.9)      // white paper is the brightest thing in the dusk; the coarse light volume makes it too dim
    lit.addAssign(glowOn(P, n, paper, body).mul(select(wing, mix(0.8, 1, smoothstep(0, 0.25, s)), 0.85)))      // the lamps it passes, one by one
    if (!cut) return T.vec4(lit, 1)
    const z = T.positionView.z.negate(), behind = float(0.05).div(T.max(motes.depth.sample(motes.window.xy.add(T.screenUV.mul(motes.window.zw))).x, 1e-7)), seen = clamp(behind.sub(z).add(0.018).div(0.012), 0, 1)
    return T.vec4(lit.mul(seen), seen)
  })()
  return m }
  const d = new THREE.MeshBasicNodeMaterial({ side: THREE.DoubleSide }); d.positionNode = pos
  const mesh = new THREE.Mesh(g, material(true)), caster = new THREE.Mesh(g, d); mesh.name = 'plane'; mesh.frustumCulled = caster.frustumCulled = false; planeMap.scene.add(caster)
  return { mesh, solid: material(false), sync() { mesh.updateMatrixWorld(); caster.position.copy(mesh.position); caster.quaternion.copy(mesh.quaternion); caster.updateMatrixWorld(); planeMap.follow(mesh.position, 0.42, 120) } }
}
