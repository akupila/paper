import * as THREE from 'three/webgpu'
import { T } from './tsl'
import { WORLD } from './city'
import { foot, uTime } from './env'
import { hash12, vnoise, ign } from './noise'
import { download } from './pack'
import { reflectCity } from './gi'
import { shade, viewDir } from './shading'
import { picture, HALF } from './textures'
import { GAIN, roomAt } from './rooms'
import { skyRadiance } from './sky'
import { DEEP, LAMP, WX } from './weather'
const { Fn, If, vec2, vec3, float, attribute, varying, texture, positionPrevious, select, mix, step, smoothstep, clamp, abs, min, max, floor, fract, dot, normalize, length, pow, cos, sin, exp, cameraPosition, positionWorld } = T

/** Kinds of face that make up one shop: its front, the board with the name, the sign that sticks out, and the awning. */
const FRONT = 0, BOARD = 1, BLADE = 2, AWNING = 3, EM = 28, ROW = 36, PAD = 4, DEPTH = 0.12
/** Unit pieces; `part` says which rule in the vertex shader places them. x runs to the right along the wall, y up, z out into the street. */
function pieces() {
  const p: number[] = [], n: number[] = [], k: number[] = [], idx: number[] = []
  const quad = (part: number, a: number[], b: number[], c: number[], d: number[], nn: number[]) => { const o = p.length / 3; for (const v of [a, b, c, d]) { p.push(...v); n.push(...nn); k.push(part) } idx.push(o, o + 1, o + 2, o, o + 2, o + 3) }
  const box = (part: number, faces: string) => {
    if (faces.includes('f')) quad(part, [-.5, 0, 1], [.5, 0, 1], [.5, 1, 1], [-.5, 1, 1], [0, 0, 1])
    if (faces.includes('l')) quad(part, [-.5, 0, 0], [-.5, 0, 1], [-.5, 1, 1], [-.5, 1, 0], [-1, 0, 0])
    if (faces.includes('r')) quad(part, [.5, 0, 1], [.5, 0, 0], [.5, 1, 0], [.5, 1, 1], [1, 0, 0])
    if (faces.includes('t')) quad(part, [-.5, 1, 1], [.5, 1, 1], [.5, 1, 0], [-.5, 1, 0], [0, 1, 0])
    if (faces.includes('b')) quad(part, [-.5, 0, 0], [.5, 0, 0], [.5, 0, 1], [-.5, 0, 1], [0, -1, 0])
  }
  box(FRONT, 'flrt'); box(BOARD, 'flrtb'); box(BLADE, 'flrtb')
  quad(AWNING, [-.5, 0, 1], [.5, 0, 1], [.5, 1, 0], [-.5, 1, 0], [0, 0.87, 0.49]); quad(AWNING, [-.5, -.32, 1], [.5, -.32, 1], [.5, 0, 1], [-.5, 0, 1], [0, 0, 1])
  const g = new THREE.InstancedBufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(p, 3)); g.setAttribute('nor', new THREE.Float32BufferAttribute(n, 3)); g.setAttribute('part', new THREE.Float32BufferAttribute(k, 1)); g.setIndex(idx); return g
}
type Shops = { atlas: number[], shops: number[][] }
/** Shop fronts with the names that are really there. The rooms behind the glass are pictures: where a line of sight meets the walls of the room is worked out, and that point looked up. */
export async function makeShops(scene: THREE.Scene) {
  const [data, letters] = await Promise.all([download(`${WORLD}/shops.json`).then(b => b.text()).then(t => JSON.parse(t) as Shops), download(`${WORLD}/signs${HALF}.webp`).then(picture)])
  { const t = letters; t.generateMipmaps = true; t.minFilter = THREE.LinearMipmapLinearFilter; t.magFilter = THREE.LinearFilter; t.anisotropy = 4; t.format = THREE.RedFormat }      // a distance field: one number per point
  const n = data.shops.length, [AW, AH] = data.atlas, g = pieces(), put = (name: string, from: number, scale = 1) => { const a = new Float32Array(n * 4); data.shops.forEach((s, i) => { for (let k = 0; k < 4; k++) a[i * 4 + k] = s[from + k] * scale }); g.setAttribute(name, new THREE.InstancedBufferAttribute(a, 4)) }
  put('iA', 0); put('iB', 4); put('iC', 8); put('iD', 12); put('iE', 16); g.instanceCount = n
  const vP = varying(vec3(0)), vN = varying(vec3(0)), vPart = varying(float(0)), vB = varying(attribute('iB', 'vec4')).setInterpolation('flat', 'first'), vC = varying(attribute('iC', 'vec4')).setInterpolation('flat', 'first'), vD = varying(attribute('iD', 'vec4')).setInterpolation('flat', 'first'), vE = varying(attribute('iE', 'vec4')).setInterpolation('flat', 'first'), vY = varying(attribute('iA', 'vec4').w).setInterpolation('flat', 'first')
  const m = new THREE.MeshBasicNodeMaterial({ fog: false, side: THREE.DoubleSide })
  m.positionNode = Fn(() => {
    const q = attribute('position', 'vec3'), part = attribute('part', 'float'), a = attribute('iA', 'vec4'), b = attribute('iB', 'vec4'), N = vec3(cos(a.w), 0, sin(a.w).negate()), R = vec3(N.z, 0, N.x.negate())
    const extra = b.w.mod(4), awn = step(3.5, b.w), w = b.x, H = b.y, blade = extra.greaterThan(0.5)
    const l = select(part.lessThan(0.5), vec3(q.x.mul(w), q.y.mul(H), q.z.mul(DEPTH)), select(part.lessThan(1.5), vec3(q.x.mul(w.sub(0.06)), H.sub(1.02).add(q.y.mul(0.86)), q.z.mul(0.13).add(DEPTH)),
      select(part.lessThan(2.5), select(blade, vec3(w.mul(0.5).sub(0.22).add(q.x.mul(0.10)), H.sub(0.98).add(q.y.mul(0.78)), q.z.mul(0.78).add(0.34)), vec3(0)), select(awn.greaterThan(0.5), vec3(q.x.mul(w.sub(0.15)), H.sub(1.72).add(q.y.mul(0.66)), q.z.mul(1.25).add(DEPTH)), vec3(0))))).toVar()
    const near = step(length(a.xyz.sub(cameraPosition)), 1100); vP.assign(l); vPart.assign(part); const k = attribute('nor', 'vec3'); vN.assign(R.mul(k.x).add(vec3(0, k.y, 0)).add(N.mul(k.z)))
    const at = a.xyz.add(R.mul(l.x).add(vec3(0, l.y, 0)).add(N.mul(l.z)).mul(near)).toVar(); positionPrevious.assign(at); return at
  })()
  const ink = (v: any) => pow(v.div(255), vec3(2.2)), night = WX.night ? 1 : 0, tone = vec3(...LAMP), cover = (x: any, w: any, f: any) => clamp(w.sub(abs(x)).div(f).add(0.5), 0, 1)
  /** How far inside the lettering a point is, in pixels of the atlas. */
  const glyph = (px: any) => texture(letters, vec2(px.x.div(AW), float(1).sub(px.y.div(AH)))).x.sub(0.5).mul(2 * PAD)
  const CROSS = (p: any) => min(max(abs(p.x).sub(0.33), abs(p.y).sub(0.115)), max(abs(p.x).sub(0.115), abs(p.y).sub(0.33)))
  m.maskNode = Fn(() => { const cross = vPart.greaterThan(1.5).and(vPart.lessThan(2.5)).and(vB.w.mod(4).greaterThan(1.5)), c = vec2(vP.z.sub(0.73), vP.y.sub(vB.y.sub(0.59))); return cross.not().or(CROSS(c).lessThan(0.05)) })()
  m.colorNode = Fn(() => {
    const P = positionWorld, w = vB.x, H = vB.y, kind = floor(vB.z), key = fract(vB.z), extra = vB.w.mod(4), bg = ink(vD.xyz).toVar(), fg = ink(vE.xyz).toVar(), style = vD.w, late = vE.w, V = viewDir().toVar(), n = normalize(vN).toVar()
    n.assign(select(dot(n, V).lessThan(0), n.negate(), n)); const dist = length(cameraPosition.sub(P)).toVar(), fx = foot(vP.x).max(0.002), fy = foot(vP.y).max(0.002).toVar(), px = max(fx, fy).toVar(), col = vec3(0).toVar(), x = vP.x, y = vP.y
    const open = select(late.greaterThan(0.5), step(0.04, key), step(WX.morning && !DEEP ? 0.35 : night ? 0.22 : 0.05, key)), box = style.greaterThan(0.5).and(style.lessThan(1.5)).or(style.greaterThan(2.5)).toVar(), bare = style.greaterThan(1.5).and(style.lessThan(2.5)).toVar()
    If(vPart.lessThan(0.5), () => {
      const trim = select(box, vec3(0.17, 0.175, 0.18), select(bare, vec3(0.055, 0.05, 0.045), bg.mul(0.85).add(0.006))).toVar(), flat = abs(vN.y).lessThan(0.5).and(vP.z.greaterThan(DEPTH - 0.005))
      const nb = max(floor(w.div(2.0).add(0.5)), 1), bw = w.sub(0.36).div(nb), bx = x.add(w.mul(0.5)).sub(0.18).div(bw), cell = floor(bx), lx = fract(bx).sub(0.5).mul(bw).toVar(), door = cell.equal(floor(fract(key.mul(17)).mul(nb))).toVar()
      const top = H.sub(1.12), low = select(door, 0.10, select(box.or(bare), 0.16, 0.55)).toVar(), dw = min(bw.mul(0.5).sub(0.05), 0.62), half = select(door, dw, bw.mul(0.5).sub(0.04)).toVar()
      const inX = step(0, bx).mul(step(bx, nb)), tall = cover(y.sub(low.add(top).mul(0.5)), top.sub(low).mul(0.5), fy), bar = cover(y.sub(2.52), float(0.035), fy).mul(select(door.or(box.not()), 1, 0))
      const glass = inX.mul(cover(lx, half, fx)).mul(tall).mul(float(1).sub(bar)).mul(float(1).sub(select(door.and(dw.greaterThan(0.55)), cover(lx, float(0.03), fx).mul(step(y, 2.5)), 0))).mul(select(flat, 1, 0)).toVar()
      // painted wood or metal around the glass, with a panel below the window
      const panel = select(box.or(bare).or(door), 0, smoothstep(0.02, 0.0, abs(max(abs(lx).sub(bw.mul(0.5).sub(0.16)), abs(y.sub(0.3)).sub(0.15))))), worn = vnoise(vec2(x.mul(3), y.mul(0.8)).add(key.mul(90))).mul(0.25).add(0.85), spill = float(night).mul(0.9).add(0.1).mul(open)
      const frame = shade({ n, albedo: trim.mul(worn).mul(float(1).sub(panel.mul(0.45))), rough: 0.42 }).toVar(); frame.addAssign(trim.mul(tone).mul(vec3(1, 0.75, 0.48)).mul(spill).mul(smoothstep(0.2, 3.3, y)).mul(0.7))
      const handle = select(door, cover(abs(lx).sub(0.09), float(0.018), fx).mul(cover(y.sub(1.1), float(0.28), fy)), 0)
      col.assign(frame)
      If(glass.greaterThan(0.003), () => {
        // the room, 6 x 3.3 x 5 m in its own measure; wide shops have several
        const nr = max(floor(w.div(6.6).add(0.5)), 1), rw = w.div(nr), sx = float(6).div(rw), sy = float(3.3).div(H.sub(0.95)), rx = fract(x.div(w).add(0.5).mul(nr)).sub(0.5).mul(6), R = vec3(n.z, 0, n.x.negate()), vz = max(dot(V, n), 0.05)
        const o = vec2(clamp(rx, -2.99, 2.99), clamp(y.sub(0.04).mul(sy).sub(1.65), -1.64, 1.64)), d = vec2(dot(V, R).mul(sx), V.y.mul(sy)).div(vz).negate(), room = floor(x.div(w).add(0.5).mul(nr))
        const id = kind.mul(2).add(step(0.5, fract(key.mul(7).add(room.mul(0.5))))), flip = select(fract(key.mul(31).add(room.mul(0.37))).greaterThan(0.5), -1, 1), lit = roomAt(o, d, id, flip, px.mul(sx)).mul(mix(0.045, 1, open)).mul(tone).mul(GAIN)
        const F = float(0.045).add(pow(float(1).sub(clamp(dot(V, n), 0, 1)), 5).mul(0.95)).toVar(), gn = normalize(n.add(R.mul(hash12(vec2(cell, key.mul(60))).sub(0.5).mul(0.012)))), Rr = V.negate().reflect(gn).toVar(), refl = vec3(0).toVar()
        If(dist.lessThan(110), () => { refl.assign(reflectCity(P.add(n.mul(1.2)), Rr, ign(), float(0.5)).min(14)) }).Else(() => { refl.assign(skyRadiance(vec3(Rr.x, abs(Rr.y).add(0.12), Rr.z), 4).mul(0.35).min(6)) })
        // paper and lettering stuck to the pane, at eye level
        const note = step(0.62, hash12(vec2(cell, key.mul(200)))).mul(cover(lx.sub(half.mul(0.55)), float(0.15), fx)).mul(cover(y.sub(1.55), float(0.21), fy)).mul(0.85)
        const pane = lit.mul(float(1).sub(F)).add(refl.mul(F)); const paper = shade({ n, albedo: mix(vec3(0.62, 0.60, 0.55), bg.add(0.05), 0.5), rough: 0.8 }).add(lit.mul(0.12))
        col.assign(mix(col, mix(mix(pane, paper, note), vec3(0.35, 0.33, 0.30).mul(night ? 0.5 : 1.4), handle), glass))
      })
    }).ElseIf(vPart.lessThan(1.5), () => {
      const yc = H.sub(0.59), dy = y.sub(yc), front = abs(vP.z.sub(DEPTH + 0.13)).lessThan(0.004), tw = vC.z, size = min(select(bare, 0.44, 0.47), w.mul(0.88).mul(EM).div(tw.sub(2 * PAD))).toVar(), s = float(EM).div(size), q = vec2(x, dy).mul(s).toVar(), inside = abs(q.x).lessThan(tw.mul(0.5).sub(0.5)).and(abs(q.y).lessThan(ROW / 2 - 0.5)).and(front)
      const inner = glyph(vec2(vC.x.add(tw.mul(0.5)).add(clamp(q.x, tw.mul(-0.5).add(0.5), tw.mul(0.5).sub(0.5))), vC.y.add(ROW / 2).sub(clamp(q.y, -ROW / 2 + 0.5, ROW / 2 - 0.5)))).div(s).toVar(), text = select(inside, clamp(inner.div(px).add(0.5), 0, 1), 0).toVar(), halo = select(inside, smoothstep(-0.055, 0, inner), 0)
      const ground = bg.toVar(), letter = fg.toVar()
      If(style.greaterThan(2.5), () => {      // the striped boards of the convenience stores
        const seven = style.lessThan(3.5), t = dy.div(0.86).add(0.5), st = select(seven, select(t.greaterThan(0.80), vec3(0.90, 0.28, 0.02), select(t.lessThan(0.12), vec3(0.72, 0.02, 0.02), select(t.lessThan(0.24), vec3(0.01, 0.30, 0.10), ground))), select(t.greaterThan(0.72), vec3(0.01, 0.36, 0.14), select(t.lessThan(0.22), vec3(0.01, 0.25, 0.55), ground))); ground.assign(st)
      })
      const rim = max(abs(dy).sub(0.40), abs(x).sub(w.mul(0.5).sub(0.06))), edge = select(box, 0, smoothstep(0.012, 0.0, abs(rim))).mul(0.35), base = mix(ground, letter, text).mul(float(1).sub(edge)), on = select(late.greaterThan(0.5), 1, step(0.1, key))
      col.assign(shade({ n, albedo: select(bare, mix(vec3(0.075, 0.07, 0.065), letter, text), base), rough: select(box, 0.25, 0.5) }))
      const tube = smoothstep(0.46, 0.1, abs(dy)).mul(0.35).add(0.75)
      col.addAssign(select(box, base.mul(tone).mul(tube).mul(night ? 2.1 : 1.0), select(bare, letter.mul(text).mul(night ? 3.2 : 1.3).add(vec3(1, 0.72, 0.42).mul(halo.mul(float(1).sub(text))).mul(night ? 0.8 : 0.15)).mul(tone),
        base.mul(vec3(1, 0.78, 0.52)).mul(tone).mul(smoothstep(-0.6, 0.5, dy).mul(abs(fract(x.div(1.3)).sub(0.5)).mul(-1.1).add(1))).mul(night ? 1.5 : 0.25))).mul(on))
    }).ElseIf(vPart.lessThan(2.5), () => {
      const c = vec2(vP.z.sub(0.73), y.sub(H.sub(0.59))).toVar(), side = abs(vN.y).lessThan(0.5).and(abs(dot(n, vec3(cos(vY), 0, sin(vY).negate()))).lessThan(0.5)), right = vec3(cos(vY), 0, sin(vY).negate()), flip = dot(vec3(n.z, 0, n.x.negate()), right).sign()
      If(extra.greaterThan(1.5), () => {
        const e = CROSS(c), wave = fract(length(c).mul(3.2).sub(uTime.mul(0.42))), rings = smoothstep(0.30, 0.06, abs(wave.sub(0.5))).mul(0.75).add(0.25), dots = smoothstep(0.5, 0.2, length(fract(c.mul(26)).sub(0.5))).mul(0.6).add(0.4)
        col.assign(select(side, vec3(0.02, 1, 0.28).mul(mix(rings, 0.6, smoothstep(0.004, 0.02, px))).mul(mix(dots, 0.7, smoothstep(0.004, 0.012, px))).mul(smoothstep(0.03, -0.01, e)).mul(WX.night ? 5 : 7).add(0.02), shade({ n, albedo: vec3(0.35), rough: 0.4 })))
      }).Else(() => {
        const s = float(EM / 0.46), q = vec2(c.x.mul(flip), c.y).mul(s), ins = max(abs(q.x), abs(q.y)).lessThan(ROW / 2 - 1), text = select(ins.and(side), clamp(glyph(vec2(vC.x.add(vC.z).add(ROW / 2).add(clamp(q.x, -17, 17)), vC.y.add(ROW / 2).sub(clamp(q.y, -17, 17)))).div(s).div(px).add(0.5), 0, 1), 0), base = mix(bg, fg, text)
        col.assign(shade({ n, albedo: base, rough: 0.35 }).add(base.mul(tone).mul(select(box, night ? 2.2 : 1, night ? 0.9 : 0.15))))
      })
    }).Else(() => {
      const stripes = step(0.45, fract(key.mul(13))), tone2 = mix(bg, vec3(0.66, 0.62, 0.54), stripes.mul(step(0.5, fract(x.div(0.44))))), under = step(0, dot(vN, V)), hem = smoothstep(0.02, 0.0, abs(y.sub(H.sub(1.90)))), sag = vnoise(vec2(x.mul(2), y.mul(3))).mul(0.12).add(0.9)
      const top = WX.snow ? step(0.5, vN.y).mul(under).mul(smoothstep(0.2, 0.45, vnoise(P.xz.mul(1.4)))) : float(0)
      col.assign(shade({ n, albedo: mix(tone2.mul(sag).mul(float(1).sub(hem.mul(0.3))), vec3(0.78, 0.82, 0.88), top), rough: 0.9, matte: true })); col.addAssign(tone2.mul(tone).mul(vec3(1, 0.70, 0.40)).mul(mix(1, 0.12, under)).mul(night ? 1.1 : 0.35).mul(open).mul(exp(vP.z.mul(-0.5))))      // lit from the window below, and glowing through the cloth
    })
    return min(col, vec3(60))
  })()
  const mesh = new THREE.Mesh(g, m); mesh.frustumCulled = false; mesh.renderOrder = -1; mesh.name = 'shops'; scene.add(mesh); return mesh
}
