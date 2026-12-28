import * as THREE from 'three/webgpu'
import { T } from './tsl'
import { uTime, detail3d } from './env'
import { vnoise } from './noise'
import { motes } from './particles'
import { WX, LAMP } from './weather'
import { WORLD } from './city'
import { download } from './pack'
import { Stream, type Models } from './props'
const { Fn, vec2, vec3, vec4, float, attribute, varying, cameraPosition, max, min, abs, exp, pow, smoothstep, length, clamp, sin, cos } = T

type Line = { kind: string, n: number, off: number, v: number, turn: boolean, pier: boolean[], pts: number[] }
/** Length, width, how strongly its lights play on the water, and their colour. */
const HULLS: Record<string, [number, number, number, number[]]> = {
  siferry: [92, 21, 1.1, [1, 0.70, 0.40]], nyferry: [26, 8, 0.8, [1, 0.72, 0.44]], taxi: [18, 6, 0.7, [1, 0.70, 0.36]], tug: [26, 8.4, 0.35, [1, 0.72, 0.44]], yakata: [21, 4.8, 1.3, [1, 0.30, 0.12]], waterbus: [30, 7.4, 0.9, [1, 0.72, 0.44]],
  mouche: [46, 8.4, 1.5, [1, 0.76, 0.48]], batobus: [34, 6.2, 0.9, [1, 0.70, 0.38]], abra: [11, 3.2, 0.7, [1, 0.70, 0.36]], dhow: [32, 8, 1.4, [1, 0.62, 0.28]], suokki: [33, 8.6, 0.8, [1, 0.72, 0.44]], harbour: [22, 5.6, 0.8, [1, 0.70, 0.40]], motor: [8.6, 2.9, 0.2, [1, 0.72, 0.44]],
}
const SEA = -1.8, REACH = 2600, CAP = 24
type Boat = { l: Line, m: string, len: number, w: number, s: number, d: 1 | -1, side: number, v: number, wait: number, slow: number, yaw: number, rate: number, cur: Float32Array, prev: Float32Array, seed: number }

/** Boats on the mapped ferry lines and the river: they slow down for the pier, lie there for a while, turn and go back, keeping to the right of each other. */
export async function makeBoats(scene: THREE.Scene, models: Promise<Models>, seed = 7) {
  const [M, text] = await Promise.all([models, WX.snow && WORLD.endsWith('helsinki') ? null : download(`${WORLD}/boats.json`).then(b => b.text())]); if (!text) return null      // Helsinki's harbour is frozen in winter
  let r = seed; const rnd = () => (r = (r * 16807) % 2147483647) / 2147483647
  const lines = (JSON.parse(text) as Line[]).filter(l => M[`boat_${l.kind}`]), names = [...new Set(lines.map(l => l.kind))], draw: Record<string, Stream> = {}, boats: Boat[] = []; if (!lines.length) return null
  for (const k of names) draw[k] = new Stream(M[`boat_${k}`], 8, true, false, undefined, scene, 1).name('boat')
  const STEP = 9, at = (l: Line, s: number, o: number[]) => { const n = l.pts.length / 2, u = THREE.MathUtils.clamp(s / STEP, 0, n - 1.001), i = Math.floor(u) * 2, f = u - Math.floor(u), p = l.pts; o[0] = p[i] + (p[i + 2] - p[i]) * f; o[1] = p[i + 1] + (p[i + 3] - p[i + 1]) * f; const dx = p[i + 2] - p[i], dz = p[i + 3] - p[i + 1], L = Math.hypot(dx, dz) || 1; o[2] = dx / L; o[3] = dz / L }
  const A = [0, 0, 0, 0], B = [0, 0, 0, 0], span = (l: Line) => (l.pts.length / 2 - 1) * STEP
  const put = (b: Boat, dt: number) => {
    // the course is taken over the boat's own length, so it swings gently through the bends
    at(b.l, b.s, A); at(b.l, b.s + b.d * b.len * 0.6, B); const near = Math.hypot(B[0] - A[0], B[1] - A[1]) > 2, fx = near ? B[0] - A[0] : A[2] * b.d, fz = near ? B[1] - A[1] : A[3] * b.d, o = b.l.off * b.side
    const yaw = Math.atan2(-fz, fx) + (!b.l.turn && b.d < 0 ? Math.PI : 0); let e = yaw - b.yaw; e -= Math.round(e / 6.2831853) * 6.2831853; const most = 3.2 / b.len * dt; e = dt > 0 ? THREE.MathUtils.clamp(e * Math.min(1, dt * 0.7), -most, most) : e; b.yaw += e; if (dt > 0) b.rate += (e / dt - b.rate) * Math.min(1, dt)
    const t = uTime.value + b.seed * 50; b.cur[0] = A[0] - A[3] * o; b.cur[1] = SEA + Math.sin(t * 0.9) * 1.1 / b.len; b.cur[2] = A[1] + A[2] * o; b.cur[3] = b.yaw
  }
  for (const l of lines) for (let i = 0; i < l.n; i++) {
    const [len, w] = HULLS[l.kind], d = rnd() < 0.5 ? 1 : -1; const b: Boat = { l, m: l.kind, len, w, s: span(l) * (i + 0.15 + rnd() * 0.7) / l.n, d, side: d, v: l.v * 0.8, wait: 0, slow: 0, yaw: 0, rate: 0, cur: new Float32Array(4), prev: new Float32Array(4), seed: rnd() }
    put(b, 0); b.prev.set(b.cur); boats.push(b)
  }

  // ---- the wake, and the lights on the water. Drawn over the finished picture like the headlights, so neither smears.
  const P: number[] = [], Q: number[] = [], I: number[] = [], sheet = (kind: number, nx: number, ny: number) => { const o = P.length / 3; for (let j = 0; j <= ny; j++) for (let i = 0; i <= nx; i++) { P.push(i / nx, j / ny * 2 - 1, 0); Q.push(kind) } for (let j = 0; j < ny; j++) for (let i = 0; i < nx; i++) { const a = o + j * (nx + 1) + i; I.push(a, a + 1, a + nx + 2, a, a + nx + 2, a + nx + 1) } }
  sheet(0, 16, 2); sheet(1, 6, 6)
  const m = new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false, depthTest: false, blending: THREE.AdditiveBlending, fog: false, side: THREE.DoubleSide })
  const vL = varying(vec4(0)), vW = varying(vec3(0)), vZ = varying(float(0)), vC = varying(vec3(0)), vK = varying(float(0)), vF = varying(float(0)), vTint = varying(vec3(0)), vR = varying(vec2(0)), LONG = 4.2
  m.vertexNode = Fn(() => {
    const a = attribute('iA', 'vec4'), b = attribute('iB', 'vec4'), col = attribute('iC', 'vec4'), p = attribute('position', 'vec3'), c = cos(a.z), s = sin(a.z), fwd = vec2(c, s.negate()), right = vec2(s, c), W = vec3(0, SEA + 0.06, 0).toVar(), cam = cameraPosition, L = vec4(0).toVar(), far = length(cam.xz.sub(a.xy)).toVar()
    vK.assign(attribute('part', 'float'))
    T.If(vK.lessThan(0.5), () => {      // from the bow, which parts the water, to four lengths behind; bent by the turn it has made
      const x = p.x.mul(b.x).mul(LONG), wide = b.y.mul(0.5).add(x.mul(0.34)).add(1.5), y = p.y.mul(wide), back = max(x.sub(b.x.mul(0.5)), 0), bend = back.mul(back).mul(a.w).mul(0.5)
      W.xz.assign(a.xy.add(fwd.mul(b.x.mul(0.5).sub(x))).add(right.mul(y.add(bend)))); L.assign(vec4(x, y, b.x, b.y))
    }).Else(() => {      // the row of lit windows mirrored in the water between the boat and the eye
      const to = cam.xz.sub(a.xy).div(max(far, 1)).toVar(), H = max(cam.y.sub(SEA), 0.5), h = col.w, D = far, run = min(D.mul(h).div(h.add(H)).mul(2.6).add(2), D.mul(0.8)), side = abs(to.dot(right)), w = side.mul(b.x).mul(0.5).add(abs(to.dot(fwd)).mul(b.y).mul(0.5)), cross = vec2(to.y.negate(), to.x)
      // it starts along the hull, and is as wide on the screen all the way down, like any mirror image
      const flip = T.select(fwd.dot(cross).lessThan(0), -1, 1), lee = T.select(to.dot(right).lessThan(0), -1, 1), base = fwd.mul(p.y.mul(b.x).mul(0.46).mul(flip)).add(right.mul(lee).mul(b.y).mul(0.45)).add(cross.mul(p.y.mul(b.y).mul(0.4).mul(float(1).sub(side)))), down = p.x.mul(run)
      W.xz.assign(a.xy.add(base).add(to.mul(down)).sub(cross.mul(base.dot(cross)).mul(down.div(D)))); const graze = H.div(length(vec2(D, H))); L.assign(vec4(p.x, p.y, w, pow(float(1).sub(graze), 4).mul(0.9).add(0.04))); vR.assign(vec2(W.xz.sub(a.xy).dot(cross), W.xz.sub(a.xy).dot(to)))
    })
    const clip = T.cameraProjectionMatrix.mul(T.cameraViewMatrix).mul(vec4(W, 1)).toVar(); vL.assign(L); vW.assign(W); vZ.assign(clip.w); vC.assign(vec3(b.z, b.w, 0)); vF.assign(exp(far.mul(-0.00075)).mul(smoothstep(REACH, REACH * 0.7, far))); vTint.assign(col.xyz); return clip
  })()
  // foam is as bright as the light that falls on it
  const lit = (i: number) => WX.sun[i] * Math.sin(WX.el / 57.3) * 0.32 + WX.cloudHigh[i] * (WX.night ? 0.35 : 0.22), foam = vec3(lit(0), lit(1), lit(2))
  m.colorNode = Fn(() => {
    const scene_ = float(0.05).div(max(motes.depth.sample(T.screenUV).x, 1e-7)), soft = clamp(scene_.sub(vZ).add(vZ.mul(0.012)).add(0.12).div(0.25), 0, 1), out = vec3(0).toVar()
    T.If(vK.lessThan(0.5), () => {
      const x = vL.x, y = abs(vL.y), len = vL.z, w = vL.w, speed = vC.x, age = x.div(len.mul(LONG)), p = vW.xz
      const n = vnoise(p.mul(1.7).add(uTime.mul(0.35))).mul(0.6).add(vnoise(p.mul(4.6).sub(uTime.mul(0.5))).mul(0.4)).toVar()
      // churned water behind the stern, and the two waves that run out from the bow at a fixed angle whatever the speed
      const behind = smoothstep(len.mul(0.92), len.mul(1.04), x), churn = smoothstep(w.mul(0.46).add(x.mul(0.035)), w.mul(0.12), y).mul(behind).mul(exp(max(x.sub(len), 0).div(len.mul(-1.15))))
      const arm = y.sub(w.mul(0.42)).sub(x.mul(0.30)).div(x.mul(0.035).add(0.5)), bow = exp(arm.mul(arm).negate()).mul(exp(age.mul(-3.4))).mul(smoothstep(0, 1.5, x)), wash = smoothstep(1.4, 0.2, abs(y.sub(w.mul(0.52)))).mul(smoothstep(len.mul(1.05), 0, x)).mul(0.55)
      const k = churn.mul(smoothstep(0.22, 0.72, n.add(churn.mul(0.25)))).add(bow.mul(smoothstep(0.35, 0.75, n)).mul(0.6)).add(wash.mul(smoothstep(0.35, 0.8, n)))
      out.assign(foam.mul(k).mul(clamp(speed.mul(speed).div(42), 0, 1.3)))
    }).Else(() => {
      // broken into dashes that lie across the line of sight, finer towards the boat
      const u = vL.x, q = vR.x, rip = vnoise(vec2(q.mul(0.55), vR.y.mul(2.1).add(uTime.mul(1.7)))).mul(0.65).add(vnoise(vec2(q.mul(1.7).add(9), vR.y.mul(5).sub(uTime.mul(2.3)))).mul(0.35)).toVar(), lamps = vnoise(vec2(q.mul(0.9).add(rip.mul(1.2)), 3.7)).mul(0.9).add(0.25)
      out.assign(vTint.mul(vec3(...LAMP)).mul(lamps).mul(smoothstep(u.mul(0.35).add(0.32), 0.85, rip).add(0.06)).mul(smoothstep(0, 0.05, u)).mul(pow(clamp(float(1).sub(u), 0, 1), 2.2)).mul(smoothstep(0.98, 0.6, abs(vL.y))).mul(vL.w).mul(vC.y))
    })
    return vec4(out.mul(soft).mul(vF), 1)
  })()
  const pos = new THREE.Float32BufferAttribute(P, 3), part = new THREE.Float32BufferAttribute(Q, 1)
  const ring = [0, 1, 2].map(() => { const g = new THREE.InstancedBufferGeometry(), mk = (n: string) => { const a = new Float32Array(CAP * 4); g.setAttribute(n, new THREE.InstancedBufferAttribute(a, 4)); return a }; g.setAttribute('position', pos); g.setAttribute('part', part); g.setIndex(I); g.instanceCount = 0; const mesh = new THREE.Mesh(g, m); mesh.frustumCulled = mesh.visible = false; motes.scene.add(mesh); return { A: mk('iA'), B: mk('iB'), C: mk('iC'), g, mesh } })
  const COL = [1, 1, 1, WX.night ? -0.3 : -0.7], fr = new THREE.Frustum(), pm = new THREE.Matrix4(), ball = new THREE.Sphere(); let k = 0, tick = 0
  return {
    boats,
    update(dt: number, cam: THREE.PerspectiveCamera) {
      tick++; fr.setFromProjectionMatrix(pm.multiplyMatrices(cam.projectionMatrix, cam.matrixWorldInverse)); for (const n of names) draw[n].reset(); ring[k].mesh.visible = false; k = (k + 1) % 3; const { A: a, B: b, C: c, g, mesh } = ring[k]; let n = 0
      boats.forEach((o, i) => {
        o.prev.set(o.cur)
        if (dt > 0) {
          const L = span(o.l), left = Math.max(0, o.d > 0 ? L - o.s : o.s), pier = o.l.pier[o.d > 0 ? 1 : 0], gone = Math.max(0, o.d > 0 ? o.s : L - o.s), from = o.l.pier[o.d > 0 ? 0 : 1]
          if ((tick + i) % 12 === 0) {      // the later one in the list gives way
            o.slow = 0; const cx = Math.cos(o.yaw) * (o.l.turn ? 1 : o.d), cz = -Math.sin(o.yaw) * (o.l.turn ? 1 : o.d)
            for (let j = 0; j < i; j++) { const q = boats[j], dx = q.cur[0] - o.cur[0], dz = q.cur[2] - o.cur[2], f = dx * cx + dz * cz, w = Math.abs(dx * cz - dz * cx), room = (o.len + q.len) / 2; if (f > 0 && f < room + 45 && w < (o.w + q.w) / 2 + 4 + Math.abs(Math.sin(q.yaw - o.yaw)) * q.len * 0.6) o.slow = 1 }
          }
          let want = o.l.v; if (pier) want = Math.min(want, Math.sqrt(0.22 * left) + 0.25); if (from) want = Math.min(want, 1.2 + gone * 0.05); if (o.slow) want *= 0.12
          if (o.wait > 0) { o.wait -= dt; want = 0; if (o.wait <= 0) o.d = -o.d as 1 | -1 } else if (left < 1.5) { if (pier) { o.wait = 25 + rnd() * 30; o.v = 0 } else o.d = -o.d as 1 | -1 }
          o.v += THREE.MathUtils.clamp(want - o.v, -0.5 * dt, 0.35 * dt); o.s += o.d * o.v * dt; o.side += THREE.MathUtils.clamp(o.d - o.side, -0.05 * dt, 0.05 * dt); put(o, dt)
        }
        const e = cam.position, x = o.cur[0], z = o.cur[2], dist = Math.hypot(x - e.x, z - e.z); if (dist > REACH) return
        ball.center.set(x, 5, z); ball.radius = o.len * 4.5; if (!fr.intersectsSphere(ball)) return
        const [, , glow, tint] = HULLS[o.m]; ball.radius = o.len * 0.6 + 6; if (dist < REACH * Math.max(0.5, detail3d.k) && fr.intersectsSphere(ball)) draw[o.m].push(x, o.cur[1], z, o.yaw, 1, 1, 1, 0.5, COL, o.prev)
        if (n >= CAP) return; const q = n++ * 4, back = !o.l.turn && o.d < 0
        a[q] = x; a[q + 1] = z; a[q + 2] = o.yaw + (back ? Math.PI : 0); a[q + 3] = THREE.MathUtils.clamp(o.rate / Math.max(o.v, 1.5), -0.01, 0.01); b[q] = o.len; b[q + 1] = o.w; b[q + 2] = o.v; b[q + 3] = glow * (WX.night ? 1.1 : WX.glow * 0.12); c[q] = tint[0]; c[q + 1] = tint[1]; c[q + 2] = tint[2]; c[q + 3] = o.m === 'siferry' ? 9 : 3
      })
      for (const n of names) draw[n].commit(); g.instanceCount = n; mesh.visible = n > 0; for (const n_ of ['iA', 'iB', 'iC']) { const t = g.attributes[n_] as THREE.InstancedBufferAttribute; t.clearUpdateRanges(); t.addUpdateRange(0, n * 4); t.needsUpdate = true }
    },
  }
}
