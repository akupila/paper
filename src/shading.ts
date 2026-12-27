import { T } from './tsl'
import { sunColor, sunDir } from './env'
import { citySun, carSun, planeSun } from './shadows'
import { giSample, giEval } from './gi'
const { Fn, vec3, float, dot, max, normalize, clamp, mix, cameraPosition, positionWorld, abs, pow, exp2 } = T

export const viewDir = () => normalize(cameraPosition.sub(positionWorld))
export const schlick = (f0: any, vh: any) => f0.add(float(1).sub(f0).mul(pow(clamp(float(1).sub(vh), 0, 1), 5)))
export const ggx = (n: any, v: any, l: any, rough: any, f0: any) => {
  const h = normalize(v.add(l)), a = max(rough.mul(rough), 0.0025), nh = clamp(dot(n, h), 0, 1), nl = clamp(dot(n, l), 0, 1), nv = clamp(dot(n, v), 0.001, 1), a2 = a.mul(a)
  const d = a2.div(max(nh.mul(nh).mul(a2.sub(1)).add(1).pow(2).mul(3.14159), 1e-7)), k = rough.add(1).pow(2).div(8)
  const g = float(1).div(nl.mul(float(1).sub(k)).add(k)).div(nv.mul(float(1).sub(k)).add(k)).mul(0.25)
  return schlick(f0, clamp(dot(v, h), 0, 1)).mul(d.mul(g).min(400))
}
type Surf = { p?: any, n: any, ng?: any, albedo: any, rough?: any, f0?: any, ao?: any, trans?: any, sun?: any, emissive?: any, matte?: boolean, spec?: any }
/** Full lighting for a surface: soft sun, baked indirect light, glossy sun highlight and probe reflections. */
export function shade(s: Surf) {
  const p = s.p ?? positionWorld, n = s.n, ng = s.ng ?? n, v = viewDir().toVar(), rough = float(s.rough ?? 0.85), f0 = s.f0 ?? vec3(0.04), ao = float(s.ao ?? 1)
  const nl = dot(n, sunDir).toVar(), sh = (s.sun ?? sunAt(p, ng)).toVar()
  const gi = giSample(p.add(ng.mul(6)))
  const diff = sunColor.mul(max(nl, 0)).mul(sh).div(3.14159).add(giEval(gi, n, 0.667).mul(ao))
  let col = s.albedo.mul(diff); if (!s.matte) col = col.add(sunColor.mul(sh).mul(max(nl, 0)).mul(ggx(n, v, sunDir, rough, f0)))
  const r = v.negate().reflect(n), nv = clamp(dot(n, v), 0, 1)
  if (!s.matte) col = col.add((s.spec ?? giEval(gi, r, float(1).sub(rough.mul(0.35)) as any)).mul(envBRDF(f0, rough, nv)).mul(ao))
  if (s.trans) col = col.add(s.trans.mul(sunColor.mul(max(nl.negate(), 0)).mul(sh).div(3.14159).add(giEval(gi, n.negate(), 0.667).mul(ao))))
  return s.emissive ? col.add(s.emissive) : col
}
export const sunAt = (p: any, ng: any) => { const nl = dot(ng, sunDir); return citySun(p, ng, abs(nl)).mul(carSun(p.add(ng.mul(0.05)))).mul(planeSun(p.add(ng.mul(0.002)))) }
/** Karis' analytic fit of the environment BRDF */
export const envBRDF = (f0: any, rough: any, nv: any) => {
  const r = vec3(-1, -0.0275, -0.572).mul(rough).add(vec3(1, 0.0425, 1.04)), rw = rough.mul(0.022).sub(0.028)
  const a = r.x.mul(r.x).min(exp2(nv.mul(-9.28))).mul(r.x).add(r.y)
  return f0.mul(a.mul(-1.04).add(r.z)).add(a.mul(1.04).add(rw))
}
