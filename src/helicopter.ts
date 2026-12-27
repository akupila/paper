import * as THREE from 'three/webgpu'
import { T } from './tsl'
import { uTime } from './env'
import { shade, viewDir } from './shading'
import { motes } from './particles'
import { vnoise } from './noise'
import { WX } from './weather'
import { Flares } from './flares'
import { SEARCH, uSpotP, uSpotD } from './event'
import type { Models } from './props'
const { Fn, If, uniform, vec2, vec3, vec4, float, attribute, varying, cameraPosition, normalize, cross, max, exp, pow, select, smoothstep, length, clamp, cos, dot, round, abs } = T

/** The round of New York's police helicopter, which never leaves Manhattan: slowly past the launch deck with its searchlight on the streets, up over Tribeca and SoHo, across to the Lower East Side, and back over the bridges' ends and the Financial District. [x, y, z, speed in m/s] */
const ROUND = [[-118, 392, 150, 11], [-150, 396, -20, 11], [-95, 398, -190, 15], [60, 375, -430, 22], [240, 290, -780, 32], [430, 215, -1150, 34], [760, 185, -1340, 34], [1080, 195, -1060, 34], [1130, 225, -620, 34], [1000, 285, -180, 32], [830, 345, 220, 30], [570, 380, 540, 28], [260, 390, 740, 24], [-50, 388, 790, 22], [-250, 385, 610, 18], [-190, 388, 360, 13]]
const UP = new THREE.Vector3(0, 1, 0)

export function makeHelicopter(scene: THREE.Scene, models: Models) {
  const g = models.helicopter; if (!g) return null
  const curve = new THREE.CatmullRomCurve3(ROUND.map(p => new THREE.Vector3(...p as [number, number, number])), true, 'centripetal'); curve.arcLengthDivisions = 1600; const LEN = curve.getLength()
  // how far along the round it is at each moment, from the speed asked for at each corner
  const N = 1600, clock = [0], pace = (u: number) => { const n = ROUND.length, k = u * n, i = Math.floor(k) % n, f = k - Math.floor(k); return ROUND[i][3] + (ROUND[(i + 1) % n][3] - ROUND[i][3]) * f * f * (3 - 2 * f) }, speeds: number[] = []
  for (let i = 0; i <= N; i++) { speeds.push(pace(curve.getUtoTmapping(i / N, 0) % 1)); if (i) clock.push(clock[i - 1] + LEN / N / ((speeds[i] + speeds[i - 1]) / 2)) }
  const ROUNDTRIP = clock[N], where = (t: number) => { t = ((t % ROUNDTRIP) + ROUNDTRIP) % ROUNDTRIP; let a = 0, b = N; while (b - a > 1) { const m = (a + b) >> 1; if (clock[m] <= t) a = m; else b = m } return (a + (t - clock[a]) / (clock[b] - clock[a])) / N }
  const m = new THREE.MeshBasicNodeMaterial({ fog: false, side: THREE.DoubleSide })
  m.colorNode = Fn(() => {
    const V = viewDir().toVar(), n = normalize(T.modelWorldMatrix.mul(vec4(varying(attribute('nrm3', 'vec3')), 0)).xyz).toVar(); n.mulAssign(select(dot(n, V).lessThan(0), -1, 1))
    const c = varying(attribute('tint', 'vec3')), M = varying(attribute('mat2', 'vec2')), code = round(M.x), glass = code.equal(2), lamp = code.equal(3)
    return shade({ n, albedo: c, rough: M.y, f0: select(glass, vec3(0.09), vec3(0.05)), emissive: select(lamp, vec3(1, 0.97, 0.9).mul(WX.night ? 30 : 1), vec3(0)) }).min(400)
  })()
  const body = new THREE.Mesh(g, m); body.frustumCulled = false; body.renderOrder = 1; body.name = 'helicopter'; scene.add(body)
  const soft = (z: any, k: number) => clamp(float(0.05).div(max(motes.depth.sample(T.screenUV).x, 1e-7)).sub(z).add(k * 0.5).div(k), 0, 1), uHub = uniform(new THREE.Vector3(0, -1e4, 0)), uAxis = uniform(new THREE.Vector3(0, 1, 0)), uSide = uniform(new THREE.Vector3(1, 0, 0))
  /** Lays the turning main rotor over a finished colour: six and a half turns a second make it a grey disc with a hint of four blades. The haze goes by the depth of what lies behind, so this can't be an ordinary see-through mesh. */
  const rotor = (c: any, eye: any, to: any) => {
    const q = uHub.sub(eye).toVar(), full = length(to).toVar(), rd = to.div(full).toVar(), t = dot(q, uAxis).div(dot(rd, uAxis).add(1e-5)).toVar(), h = rd.mul(t).sub(q).toVar(), r = length(h).div(5.6).toVar()
    If(t.greaterThan(0).and(t.lessThan(full)).and(r.lessThan(1)), () => {
      const a = T.atan(dot(h, cross(uAxis, uSide)), dot(h, uSide)).add(uTime.mul(41)), blade = pow(abs(cos(a.mul(2))), mix6(r)), k = smoothstep(1, 0.97, r).mul(smoothstep(0.03, 0.10, r)).mul(exp(t.mul(-0.0012)))
      c.assign(T.mix(c, WX.night ? vec3(0.05, 0.035, 0.045) : vec3(0.075, 0.07, 0.07), blade.mul(0.42).add(0.13).mul(k)))
    })
  }
  if (SEARCH) {      // the shaft of the searchlight in the haze over the city
    const b = new THREE.MeshBasicNodeMaterial({ transparent: true, depthWrite: false, depthTest: false, blending: THREE.AdditiveBlending, fog: false, side: THREE.DoubleSide }), vQ = varying(vec3(0)), vI = varying(float(0)), vZ = varying(float(0)), L = 420
    b.vertexNode = Fn(() => {
      const q = attribute('position', 'vec3'), at = uSpotP.add(uSpotD.mul(q.y.mul(L))).toVar(), to = cameraPosition.sub(at), side = normalize(cross(uSpotD, to)), W = at.add(side.mul(q.x).mul(max(q.y.mul(L).mul(0.055).add(0.2), length(to).mul(0.0016)))), clip = T.cameraProjectionMatrix.mul(T.cameraViewMatrix).mul(vec4(W, 1)).toVar()
      const mu = dot(uSpotD, normalize(cameraPosition.sub(uSpotP))); vQ.assign(q); vZ.assign(clip.w); vI.assign(pow(max(mu, 0), 6).mul(2.4).add(0.85).mul(exp(length(cameraPosition.sub(uSpotP)).mul(-0.0007)))); return clip
    })()
    b.colorNode = Fn(() => { const u = vQ.y, x = vQ.x; return vec4(vec3(0.80, 0.88, 1).mul(exp(x.mul(x).mul(-4.5))).mul(smoothstep(1, 0.7, abs(x))).mul(pow(float(1).sub(u), 1.2)).div(u.mul(5).add(0.5)).mul(vnoise(vec2(u.mul(60).sub(uTime.mul(0.4)), 3)).mul(0.5).add(0.7)).mul(vI).mul(soft(vZ, 3)).mul(0.24), 1) })()
    const o = new THREE.Mesh(new THREE.PlaneGeometry(2, 1, 1, 12).translate(0, 0.5, 0), b); o.frustumCulled = false; motes.scene.add(o)
  }
  const flares = new Flares(6), p = new THREE.Vector3(), q = new THREE.Vector3(), a = new THREE.Vector3(), f = new THREE.Vector3(), r = new THREE.Vector3(), u = new THREE.Vector3(), M4 = new THREE.Matrix4(), w = new THREE.Vector3(), aim = new THREE.Vector3()
  const lamp = (x: number, y: number, z: number, size: number, c: number[], k: number) => { w.set(x, y, z).applyMatrix4(body.matrixWorld); flares.push(w.x, w.y, w.z, size, c[0] * k, c[1] * k, c[2] * k) }
  return {
    body, curve, rotor, hub: new THREE.Vector3(), axis: new THREE.Vector3(0, 1, 0), right: new THREE.Vector3(1, 0, 0), speed: 0, round: ROUNDTRIP,
    update(t: number) {
      const s = where(t + 6), v = this.speed = speeds[Math.round(s * N)], wrap = (v: number) => ((v % 1) + 1) % 1; curve.getPointAt(s, p); curve.getPointAt(wrap(s + 12 / LEN), q); curve.getPointAt(wrap(s - 12 / LEN), a)
      f.subVectors(q, a); f.y *= 0.5; f.normalize(); q.addScaledVector(p, -2).add(a).multiplyScalar(v * v / 144 / 9.81); r.crossVectors(f, UP).normalize()      // it leans into its turns by as much as they pull
      u.copy(UP).addScaledVector(r, THREE.MathUtils.clamp(q.dot(r), -0.7, 0.7)).addScaledVector(f, 0.02 + v * 0.0017).normalize(); r.crossVectors(f, u).normalize(); f.crossVectors(u, r); p.y += Math.sin(t * 0.9) * 0.6
      body.position.copy(p).addScaledVector(u, -2); body.quaternion.setFromRotationMatrix(M4.makeBasis(f, u, r)); body.updateMatrixWorld()
this.hub.set(-0.1, 3.42, 0).applyMatrix4(body.matrixWorld); this.axis.copy(u); this.right.copy(r); uHub.value.copy(this.hub); uAxis.value.copy(u); uSide.value.copy(r)
      flares.reset(); const strobe = t % 1.1 < 0.05 ? 1 : 0, k = WX.night ? 1 : 0.35; lamp(-6, 2, -1.3, 0.55, [4, 0.15, 0.06], k); lamp(-6, 2, 1.3, 0.55, [0.1, 3.4, 0.6], k); lamp(-7.6, 3.6, 0, 0.8, [5, 5, 5.6], strobe); lamp(-1.5, 0.42, 0, 1.2, [6, 0.2, 0.08], Math.max(0, Math.sin(t * 5.2)) ** 6)
      if (SEARCH) {
        uSpotP.value.set(2.8, 0.29, -0.42).applyMatrix4(body.matrixWorld); aim.copy(p).addScaledVector(f, 130 + 70 * Math.sin(t * 0.23)).addScaledVector(r, 95 * Math.sin(t * 0.37) + 30 * Math.sin(t * 0.9)); aim.y = 0; uSpotD.value.subVectors(aim, uSpotP.value).normalize()
        w.copy(uSpotP.value); flares.push(w.x, w.y, w.z, 1.8, 6, 6.6, 7.6)
      }
      flares.commit()
    },
  }
}
const mix6 = (r: any) => T.mix(3, 26, clamp(r, 0, 1))

